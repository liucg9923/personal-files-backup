#!/usr/bin/env python3
"""One persistent Optuna study, one sequential GPU training worker.

Run eight workers via run_optuna_4gpu.sh. Training runs in an isolated child
process so failed/OOM trials release CUDA memory completely.
"""
import argparse
from contextlib import contextmanager
import csv
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import time

import optuna
from optuna.trial import TrialState

HERE = Path(__file__).resolve().parent
PRETRAIN_ROOT = Path("/data/lizongming/DeepRSMA/CoPRA_data/runs/vq_final_20260920_000141_3293498")
DIRECTIONS = dict(mse="minimize", rmse="minimize", scc="maximize", pcc="maximize")
REPORT_METRICS = ("mse", "rmse", "mae", "scc", "pcc")
SPACE = dict(lr=[float(f"{i}e-5") for i in range(1, 11)],
             batch_size=list(range(4, 33, 4)), dropout=[i / 20 for i in range(1, 8)],
             branch_layers=[2, 3, 4], joint_layers=[2, 3, 4], seed=[0, 2**31 - 1])


class RecoverableTrialError(RuntimeError):
    pass


def write_json(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


@contextmanager
def worker_lock(directory):
    """OS lock releases even after SIGKILL; duplicate study workers are rejected."""
    with (directory / "worker.lock").open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            stream.seek(0, os.SEEK_END)
            if stream.tell() == 0:
                stream.write(b"0")
                stream.flush()
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError(f"Study already has a worker: {directory}") from exc
        else:
            import fcntl
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError(f"Study already has a worker: {directory}") from exc
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def sample_params(trial):
    return dict(lr=trial.suggest_categorical("lr", SPACE["lr"]),
                batch_size=trial.suggest_int("batch_size", 4, 32, step=4),
                dropout=trial.suggest_categorical("dropout", SPACE["dropout"]),
                branch_layers=trial.suggest_int("branch_layers", 2, 4),
                joint_layers=trial.suggest_int("joint_layers", 2, 4),
                seed=trial.suggest_int("seed", *SPACE["seed"]))


def training_command(a, params, output, validation_only=True):
    command = [sys.executable, "-u", str(HERE / "train.py"),
               "--dataset", a.dataset, "--csv", str(a.csv),
               "--processed-dir", str(a.processed_dir), "--pretrained", str(a.pretrained),
               "--pretrained-mode", "backbone", "--pretrained-depth-policy", "repeat-last",
               "--gpu", "0", "--epochs", str(a.epochs), "--patience", "0",
               "--correlation-mode", "max", "--scheduler-metric", a.metric,
               "--eval-batch-size", str(a.eval_batch_size), "--num-workers", str(a.num_workers),
               "--threads", str(a.threads), "--weight-decay", str(a.weight_decay),
               "--micro-batch-size", str(a.micro_batch_size), "--amp-dtype", a.amp_dtype,
               "--activation-checkpointing" if a.activation_checkpointing else "--no-activation-checkpointing",
               "--amp" if a.amp else "--no-amp", "--out-dir", str(output),
               "--folds", *map(str, a.folds)]
    if validation_only:
        command.append("--validation-only")
    for key, value in params.items():
        command.extend(["--" + key.replace("_", "-"), f"{value:.0e}" if key == "lr" else str(value)])
    return command


def selection_score(summary, metric, expected_folds):
    entry = summary["validation_by_selection"][metric]
    values = entry[metric]["values"]
    if entry["folds_with_finite_selection"] != expected_folds or len(values) != expected_folds:
        raise RecoverableTrialError(f"{metric}: missing finite selection in one or more folds")
    if not all(math.isfinite(v) for v in values):
        raise RecoverableTrialError(f"{metric}: nonfinite validation score")
    # Equal-weight mean of independently selected per-fold validation scores.
    return sum(values) / len(values)


def clean_json(value):
    if isinstance(value, dict):
        return {k: clean_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean_json(v) for v in value]
    return None if isinstance(value, float) and not math.isfinite(value) else value


def remove_trial_checkpoints(study_dir, number):
    # Only generated model files within this study's numbered trial directory.
    directory = study_dir / "trials" / f"trial_{number:05d}" / "training"
    if not directory.resolve().is_relative_to(study_dir.resolve()):
        raise ValueError("Checkpoint cleanup escaped the study directory")
    for path in directory.glob("fold_*/best_val_*.pt"):
        path.unlink()


def metric_rows(trials, objective_metric):
    """One row = one trial + one epoch-selection rule, all companion metrics."""
    rows = []
    for trial in trials:
        for selection, result in trial.user_attrs.get("validation_by_selection", {}).items():
            row = dict(trial=trial.number, state=trial.state.name,
                       objective_metric=objective_metric, objective_value=trial.value,
                       selection=selection, is_objective_selection=selection == objective_metric,
                       folds=json.dumps(result.get("folds", [])),
                       epochs=json.dumps(result.get("epochs", [])),
                       folds_with_finite_selection=result["folds_with_finite_selection"], **trial.params)
            for metric in REPORT_METRICS:
                values = result[metric]
                row[f"val_{metric}_mean"] = values["mean"]
                row[f"val_{metric}_std"] = values["std"]
                row[f"val_{metric}_n_finite"] = values.get("n_finite", sum(
                    v is not None and math.isfinite(v) for v in values["values"]))
            rows.append(row)
    return rows


def write_metric_csv(path, rows):
    fields = ["trial", "state", "objective_metric", "objective_value", "selection",
              "is_objective_selection", "folds", "epochs", "folds_with_finite_selection",
              *SPACE, *[f"val_{m}_{suffix}" for m in REPORT_METRICS for suffix in ("mean", "std", "n_finite")]]
    temporary = path.with_suffix(".csv.tmp")
    with temporary.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def export_study(study, a, study_dir):
    temporary = study_dir / "trials.csv.tmp"
    study.trials_dataframe().to_csv(temporary, index=False)
    temporary.replace(study_dir / "trials.csv")
    write_metric_csv(study_dir / "trial_metrics.csv", metric_rows(study.get_trials(deepcopy=False), a.metric))
    completed = study.get_trials(deepcopy=False, states=(TrialState.COMPLETE,))
    if not completed:
        return
    best = study.best_trial
    trial_dir = study_dir / "trials" / f"trial_{best.number:05d}"
    params = best.params
    best_output = study_dir / f"best_trial_{best.number:05d}_evaluation"
    runtime = best.user_attrs.get("runtime", {})
    replay_args = copy.copy(a)
    replay_args.micro_batch_size = runtime.get("micro_batch_size", a.micro_batch_size)
    replay_args.eval_batch_size = runtime.get("eval_batch_size", a.eval_batch_size)
    command = training_command(replay_args, params, best_output, validation_only=False)
    results = best.user_attrs.get("validation_by_selection", {})
    write_metric_csv(study_dir / "best_metrics.csv", metric_rows([best], a.metric))
    write_json(study_dir / "best_params.json", dict(
        dataset=a.dataset, metric=a.metric, direction=DIRECTIONS[a.metric],
        trial=best.number, value=best.value, params=params,
        selection="mean across folds of each fold's best validation epoch",
        checkpoint_directory=str(trial_dir / "training"),
        selected_validation_metrics=results.get(a.metric),
        runtime=runtime,
        results=results,
        evaluation_command=command))
    # Can reproduce the winning initialization/training and evaluate held-out test rows.
    shell_command = "CUDA_VISIBLE_DEVICES=" + shlex.quote(str(a.gpu)) + " " + shlex.join(command)
    (study_dir / "rerun_best.sh").write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + shell_command + "\n", encoding="utf-8")
    if a.keep_checkpoints == "best":
        for trial in study.get_trials(deepcopy=False):
            if trial.state.is_finished() and trial.number != best.number:
                remove_trial_checkpoints(study_dir, trial.number)


def preflight(a):
    import numpy as np
    import pandas as pd
    import torch
    from argparse import Namespace
    from dataset import PRADataset, label_col
    from model import PRAHierarchicalJointRegressor
    from pretrain_io import read_checkpoint, load_for_finetuning
    from train import split

    if not a.allow_cpu:
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is unavailable; use --allow-cpu only for local smoke tests")
    torch.set_num_threads(a.threads)
    checkpoint = read_checkpoint(a.pretrained)
    pretraining_csv = checkpoint.get("protocol", {}).get("pretraining_csv", "")
    pretraining_name = str(pretraining_csv).replace("\\", "/").rsplit("/", 1)[-1]
    if pretraining_name in ("PRA201.csv", "PRA310.csv") and pretraining_name != f"{a.dataset}.csv":
        raise ValueError(f"Wrong dataset checkpoint: {a.dataset} was given weights pretrained from {pretraining_name}")
    print(f"Dataset={a.dataset}; pretrained={a.pretrained}", flush=True)
    if checkpoint.get("protocol", {}).get("smoke_test") and not a.allow_cpu:
        raise ValueError("Refusing smoke-test pretrained checkpoint for a real GPU search")
    model_args = dict(checkpoint["model_args"], branch_layers=4, joint_layers=4)
    model = PRAHierarchicalJointRegressor(Namespace(**model_args))
    load_for_finetuning(model, a.pretrained, depth_policy="repeat-last")
    df = pd.read_csv(a.csv)
    feature_ids = set()
    for fold in a.folds:
        train, val, test, explicit_test = split(df, fold)
        partitions = {"train": train, "val": val}
        if explicit_test:
            partitions["test"] = test
        partition_ids = {name: set(part["PDB"].astype(str).str.strip()) for name, part in partitions.items()}
        for left, right in (("train", "val"), ("train", "test"), ("val", "test")):
            overlap = partition_ids.get(left, set()) & partition_ids.get(right, set())
            if overlap:
                raise ValueError(f"fold_{fold}: overlapping PDB IDs in {left}/{right}: {sorted(overlap)[:5]}")
        for part in (train, val):
            if not np.isfinite(pd.to_numeric(part[label_col(part)], errors="raise").to_numpy(dtype=float)).all():
                raise ValueError(f"fold_{fold}: nonfinite train/validation labels")
            data = PRADataset(part, a.processed_dir)
            data[0]
            feature_ids.update(part["PDB"].astype(str).str.strip())
    manifest = {pid: digest(a.processed_dir / f"{pid}.pt") for pid in sorted(feature_ids)}
    feature_hash = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    print(f"Preflight OK: {a.dataset}, folds={a.folds}, pretrained backbone + three frozen codebooks", flush=True)
    return feature_hash


def objective(a, study_dir, trial):
    params = sample_params(trial)
    trial_dir = study_dir / "trials" / f"trial_{trial.number:05d}"
    trial_dir.mkdir(parents=True, exist_ok=False)
    output = trial_dir / "training"
    write_json(trial_dir / "params.json", params)
    trial.set_user_attr("trial_dir", str(trial_dir))
    execute_training(a, params, trial_dir, trial)
    summary = json.loads((output / "selection_summary.json").read_text(encoding="utf-8"))
    trial.set_user_attr("validation_by_selection", clean_json(summary["validation_by_selection"]))
    selected = clean_json(summary["validation_by_selection"][a.metric])
    for metric in REPORT_METRICS:
        trial.set_user_attr(f"selected_val_{metric}", selected[metric]["mean"])
    try:
        score = selection_score(summary, a.metric, len(a.folds))
    except RecoverableTrialError:
        write_json(trial_dir / "result.json", dict(score=None, metric=a.metric,
                   status="objective unavailable in one or more folds",
                   selected_validation_metrics=selected,
                   validation_by_selection=clean_json(summary["validation_by_selection"])))
        raise
    write_json(trial_dir / "result.json", dict(score=score, metric=a.metric,
               runtime=trial.user_attrs["runtime"],
               selected_validation_metrics=selected,
               validation_by_selection=clean_json(summary["validation_by_selection"])))
    return score


def is_cuda_oom(tail):
    text = tail.lower()
    return "out of memory" in text and ("cuda" in text or "torch.outofmemoryerror" in text)


def run_child(command, env, log_path):
    with log_path.open("w", encoding="utf-8") as log:
        child = subprocess.Popen(command, cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            return child.wait()
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


def execute_training(a, params, trial_dir, trial):
    """Retry an entire trial with the same seed/effective batch after CUDA OOM."""
    output = trial_dir / "training"
    current = copy.copy(a)
    current.micro_batch_size = min(a.micro_batch_size, params["batch_size"])
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(a.gpu), PYTHONUNBUFFERED="1")
    env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    if a.allow_cpu:
        env["CUDA_VISIBLE_DEVICES"] = ""
    attempts = []
    while True:
        command = training_command(current, params, output)
        write_json(trial_dir / "command.json", command)
        write_json(trial_dir / f"command_attempt_{len(attempts):02d}.json", command)
        log_path = trial_dir / "train.log"
        print(f"Trial {trial.number}: {params}; micro_batch={current.micro_batch_size}; log={log_path}", flush=True)
        code = run_child(command, env, log_path)
        runtime = dict(micro_batch_size=current.micro_batch_size, eval_batch_size=current.eval_batch_size,
                       effective_batch_size=params["batch_size"], activation_checkpointing=a.activation_checkpointing,
                       amp_dtype=a.amp_dtype, oom_retries=len(attempts), gpu=str(a.gpu))
        trial.set_user_attr("runtime", runtime)
        write_json(trial_dir / "runtime.json", dict(**runtime, failed_attempts=attempts))
        if code == 0:
            return
        with log_path.open("rb") as log:
            log.seek(max(0, log_path.stat().st_size - 16000))
            tail = log.read().decode("utf-8", errors="replace")
        trial.set_user_attr("failure_tail", tail[-4000:])
        if is_cuda_oom(tail):
            if a.no_oom_micro_fallback:
                raise RecoverableTrialError(
                    f"Trial {trial.number}: CUDA OOM at micro-batch {current.micro_batch_size}; "
                    f"micro-batch fallback is disabled. See {log_path}"
                )
            if current.micro_batch_size > 1 or current.eval_batch_size > 1:
                attempts.append(dict(micro_batch_size=current.micro_batch_size, eval_batch_size=current.eval_batch_size,
                                     exit_code=code, reason="CUDA OOM"))
                log_path.rename(trial_dir / f"oom_attempt_{len(attempts):02d}.log")
                if output.exists():
                    failed = trial_dir / f"oom_attempt_{len(attempts):02d}"
                    output.rename(failed)
                    # Keep logs/metrics, discard only this failed attempt's generated models.
                    for path in failed.glob("fold_*/best*.pt"):
                        path.unlink()
                current.micro_batch_size = max(1, current.micro_batch_size // 2)
                current.eval_batch_size = 1
                print(f"CUDA OOM: restarting the SAME trial at micro batch {current.micro_batch_size}; effective batch remains {params['batch_size']}", flush=True)
                continue
            raise RecoverableTrialError(f"Trial {trial.number}: CUDA OOM even at micro/eval batch 1; see {log_path}")
        if "Nonfinite affinity loss" in tail:
            raise RecoverableTrialError(f"Trial {trial.number}: nonfinite loss; see {log_path}")
        raise RuntimeError(f"Training exited {code}; stopping study to avoid repeating a code/data error. See {log_path}\n{tail[-2000:]}")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, choices=["PRA201", "PRA310"])
    parser.add_argument("--metric", required=True, choices=DIRECTIONS)
    parser.add_argument("--gpu", default="0", help="Physical CUDA device, worker sees it as cuda:0")
    parser.add_argument("--data-root", type=Path, default=HERE.parent)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--processed-dir", type=Path)
    parser.add_argument("--pretrained", type=Path)
    parser.add_argument("--out-root", type=Path, help="Default: DATA_ROOT/runs/optuna_4090_v3, same as launcher")
    parser.add_argument("--trials", type=int, default=500, help="Total attempted trials, including prior runs and failures")
    parser.add_argument("--timeout-hours", type=float, default=168, help="Per invocation: stop starting new trials after this time; 0 disables")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--folds", type=int, nargs="+", default=list(range(5)))
    parser.add_argument("--eval-batch-size", type=int, default=1)
    parser.add_argument("--micro-batch-size", type=int, default=2)
    parser.add_argument("--no-oom-micro-fallback", action="store_true",
                        help="Fail an OOM trial instead of retrying with a smaller micro batch")
    parser.add_argument("--activation-checkpointing", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--amp-dtype", choices=["auto", "bfloat16", "float16"], default="auto")
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--weight-decay", type=float, default=3e-6)
    parser.add_argument("--amp", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--keep-checkpoints", choices=["best", "all"], default="best")
    parser.add_argument("--allow-cpu", action="store_true", help="Synthetic/local testing only")
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--export-only", action="store_true", help="Refresh summaries without loading data or starting trials")
    a = parser.parse_args(argv)
    if min(a.trials, a.epochs, a.threads, a.eval_batch_size, a.micro_batch_size) < 1 or a.timeout_hours < 0 or a.num_workers < 0:
        parser.error("Invalid trial/training/resource limits")
    if len(set(a.folds)) != len(a.folds) or any(k not in range(5) for k in a.folds):
        parser.error("folds must be unique values in 0..4")
    a.csv = (a.csv or a.data_root / "PRA310" / "splits" / f"{a.dataset}.csv").resolve()
    a.processed_dir = (a.processed_dir or a.data_root / "PRA310" / "dual3d_interface256_rich").resolve()
    a.pretrained = (a.pretrained or PRETRAIN_ROOT / a.dataset / "pretrain" / "pretrained_codebooks.pt").resolve()
    a.out_root = (a.out_root or a.data_root / "runs" / "optuna_4090_v3").resolve()
    return a


def run_study(a, directory):
    os.environ["CUDA_VISIBLE_DEVICES"] = "" if a.allow_cpu else str(a.gpu)
    if a.export_only:
        database = directory / "study.sqlite3"
        if not database.exists():
            raise FileNotFoundError(database)
        study = optuna.load_study(study_name=f"{a.dataset}_{a.metric}", storage=f"sqlite:///{database.as_posix()}")
        saved = study.user_attrs["protocol"]
        for key in ("csv", "processed_dir", "pretrained", "epochs", "folds", "eval_batch_size", "num_workers", "threads", "weight_decay", "amp", "allow_cpu"):
            setattr(a, key, saved[key])
        for key, default in (("micro_batch_size", 32), ("activation_checkpointing", False), ("amp_dtype", "float16")):
            setattr(a,key,saved.get(key,default))
        export_study(study, a, directory)
        return
    features_sha256 = preflight(a)
    if a.check_only:
        return
    protocol = dict(version=3, dataset=a.dataset, metric=a.metric, search_space=SPACE,
                    csv=str(a.csv), csv_sha256=digest(a.csv), processed_dir=str(a.processed_dir),
                    features_sha256=features_sha256,
                    pretrained=str(a.pretrained), pretrained_sha256=digest(a.pretrained),
                    epochs=a.epochs, folds=a.folds, eval_batch_size=a.eval_batch_size,
                    micro_batch_size=a.micro_batch_size, activation_checkpointing=a.activation_checkpointing,
                    amp_dtype=a.amp_dtype,
                    oom_retry=("disabled; fail trial on OOM" if a.no_oom_micro_fallback
                               else "halve micro batch to 1; restart same trial"),
                    no_oom_micro_fallback=a.no_oom_micro_fallback,
                    attention_implementation="contract_v3",
                    weight_decay=a.weight_decay, amp=a.amp, allow_cpu=a.allow_cpu,
                    num_workers=a.num_workers, threads=a.threads,
                    depth_policy="repeat-last", codebooks="frozen", early_stopping=False,
                    pruner="NopPruner", objective="mean of per-fold best validation metric",
                    scheduler_metric=a.metric,
                    scheduler_threshold_mode="abs" if a.metric in ("scc", "pcc") else "rel")
    database = directory / "study.sqlite3"
    storage = optuna.storages.RDBStorage(url=f"sqlite:///{database.as_posix()}", engine_kwargs={"connect_args": {"timeout": 60}})
    study = optuna.create_study(study_name=f"{a.dataset}_{a.metric}", storage=storage,
                                direction=DIRECTIONS[a.metric], load_if_exists=True,
                                sampler=optuna.samplers.TPESampler(), pruner=optuna.pruners.NopPruner())
    old = study.user_attrs.get("protocol")
    if old is not None and old != protocol:
        raise ValueError("Study protocol changed. Use a new --out-root for different data/training/search settings.")
    study.set_user_attr("protocol", protocol)
    write_json(directory / "protocol.json", protocol)
    # Exclusive OS lock proves no active worker owns these interrupted trials.
    for trial in study.get_trials(deepcopy=False, states=(TrialState.RUNNING,)):
        study.tell(trial.number, state=TrialState.FAIL)
    export_study(study, a, directory)
    started = time.monotonic()

    def should_stop():
        return ((a.out_root / "STOP").exists() or (directory / "STOP").exists()
                or (a.timeout_hours > 0 and time.monotonic() - started >= a.timeout_hours * 3600))

    def callback(current, frozen):
        export_study(current, a, directory)
        if a.keep_checkpoints == "best" and frozen.state != TrialState.COMPLETE:
            remove_trial_checkpoints(directory, frozen.number)
        if should_stop():
            current.stop()

    remaining = max(0, a.trials - len(study.get_trials(deepcopy=False)))
    print(f"{study.study_name}: total target={a.trials}, remaining={remaining}; direction={DIRECTIONS[a.metric]}", flush=True)
    try:
        if remaining and not should_stop():
            study.optimize(lambda trial: objective(a, directory, trial), n_trials=remaining,
                           timeout=a.timeout_hours * 3600 if a.timeout_hours else None,
                           n_jobs=1, catch=(RecoverableTrialError,), callbacks=[callback], gc_after_trial=True)
    finally:
        export_study(study, a, directory)


def main():
    a = parse_args()
    directory = a.out_root / f"{a.dataset}_{a.metric}"
    directory.mkdir(parents=True, exist_ok=True)

    def interrupted(signum, frame):
        raise KeyboardInterrupt(f"Received signal {signum}")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    with worker_lock(directory):
        (directory / "worker.pid").write_text(str(os.getpid()), encoding="utf-8")
        try:
            run_study(a, directory)
        except KeyboardInterrupt:
            print("Worker stopped; completed trials are saved. Re-run the same command to resume.", flush=True)
        finally:
            (directory / "worker.pid").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
