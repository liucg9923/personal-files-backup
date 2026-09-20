#!/usr/bin/env python3
"""Pretrain ONLY codebooks + reconstruction heads on all PRA310 structures."""
import argparse
import hashlib
import json
import random
import sys
import platform
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import DataLoader
from config import PRA310_CSV, PROCESSED_DIR, RUNS_DIR
from dataset import move
from model import PRAHierarchicalJointRegressor
from pretrain_tasks import (StructureDataset, collate, ReconstructionHeads, set_stage,
                            encode_corrupted, pretrain_step)
from pretrain_io import FORMAT, STAGES, read_checkpoint, apply_backbone, backbone_state
from vq import usage_statistics


def seed_all(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def choose_device(name):
    if name == "auto":
        return torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    device = torch.device(name)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable")
    return device


def feature_pool(current, added, limit=8192):
    values = added if current is None else torch.cat((current, added), 0)
    if len(values) > limit:
        values = values[torch.randperm(len(values), device=values.device)[:limit]]
    return values.detach()


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage", choices=("all",) + STAGES, default="all")
    p.add_argument("--csv", default=str(PRA310_CSV))
    p.add_argument("--processed-dir", default=str(PROCESSED_DIR))
    p.add_argument("--out-dir", default=str(RUNS_DIR / "pra310_codebook_pretrain"))
    p.add_argument("--input-checkpoint", help="Continue with completed stages from this package")
    p.add_argument("--init-checkpoint", help="Optional existing affinity checkpoint: copy backbone initialization")
    p.add_argument("--device", default="auto", help="auto, cpu or cuda:0 etc.")
    p.add_argument("--epochs", type=int, default=50, help="Epochs per requested stage")
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--num-workers", type=int, default=0)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--vq-weight", type=float, default=0.1)
    p.add_argument("--mask-ratio", type=float, default=0.15)
    p.add_argument("--noise-std", type=float, default=1.0, help="Angstrom; strictly positive")
    p.add_argument("--codebook-size", type=int, default=256)
    p.add_argument("--vq-normalize", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--node-feat-dim", type=int, default=128)
    p.add_argument("--pair-feat-dim", type=int, default=64)
    p.add_argument("--joint-pair-feat-dim", type=int, default=32)
    p.add_argument("--branch-layers", type=int, default=2)
    p.add_argument("--joint-layers", type=int, default=2)
    p.add_argument("--cutoff", type=float, default=15.0)
    p.add_argument("--knn", type=int, default=15)
    p.add_argument("--distance-bins", type=int, default=32)
    p.add_argument("--max-pairs", type=int, default=2048, help="Max target PR pairs per complex; 0=all")
    p.add_argument("--init-batches", type=int, default=8)
    p.add_argument("--dead-patience", type=int, default=3, help="Unused epochs before reset; 0 disables")
    p.add_argument("--max-samples", type=int, help="Smoke test ONLY: restrict structures")
    p.add_argument("--max-batches", type=int, help="Smoke test ONLY: restrict batches per epoch")
    return p


def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    if a.epochs < 1 or a.batch_size < 1 or a.init_batches < 1 or a.threads < 1:
        p.error("epochs, batch-size, init-batches and threads must be positive")
    if not 0 < a.mask_ratio <= 1 or a.noise_std <= 0 or a.vq_weight < 0 or a.lr <= 0:
        p.error("Invalid mask/noise/loss/learning-rate configuration")
    if a.distance_bins < 2 or a.num_workers < 0 or a.dead_patience < 0 or a.max_pairs < 0:
        p.error("Invalid bins/workers/dead-patience/max-pairs")
    if a.max_batches is not None and a.max_batches < 1:
        p.error("max-batches must be positive")
    if a.input_checkpoint and a.init_checkpoint:
        p.error("Choose either input-checkpoint or init-checkpoint")
    seed_all(a.seed)
    torch.set_num_threads(a.threads)
    dev = choose_device(a.device)
    data = StructureDataset(a.csv, a.processed_dir, a.max_samples)
    if Path(a.csv).name == "PRA310.csv" and a.max_samples is None and len(data) != 310:
        raise ValueError("PRA310.csv should contain 310 unique structures; check your data")
    model = PRAHierarchicalJointRegressor(a).to(dev)
    completed = []
    initialization = "fixed_random_backbone"
    if a.input_checkpoint:
        checkpoint = read_checkpoint(a.input_checkpoint)
        apply_backbone(model, checkpoint)
        completed = list(checkpoint["completed_stages"])
        initialization = checkpoint["protocol"]["encoder_initialization"]
        if checkpoint["protocol"]["structure_ids"] != data.ids:
            raise ValueError("Stage chaining requires the same structure pool")
    elif a.init_checkpoint:
        checkpoint = torch.load(a.init_checkpoint, map_location="cpu", weights_only=True)
        state = checkpoint.get("model", checkpoint.get("state_dict", checkpoint))
        selected = {k: v for k, v in state.items() if not k.startswith("head.") and "_vq." not in k}
        current = backbone_state(model)
        expected = {k for k in current if "_vq." not in k}
        if set(selected) != expected:
            raise ValueError("Initialization checkpoint must contain every encoder/projection parameter")
        current.update(selected)
        apply_backbone(model, {"model_args": model.model_args, "backbone_state": current})
        initialization = "provided_backbone:" + str(Path(a.init_checkpoint).resolve())
    stages = [s for s in STAGES if s not in completed] if a.stage == "all" else [a.stage]
    if not stages or any(s in completed for s in stages):
        raise ValueError("Requested stage already completed; use a fresh output/checkpoint for a new experiment")
    if "complex" in stages and not {"protein", "rna"}.issubset(set(completed) | set(stages[:stages.index("complex")])):
        raise ValueError("Complex pretraining requires completed protein AND RNA codebooks")
    out = Path(a.out_dir)
    # Refuse to overwrite results; the parent directory may already exist.
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {out}")
    heads = ReconstructionHeads(a.node_feat_dim, a.distance_bins).to(dev)
    if a.input_checkpoint and "heads_state" in checkpoint:
        heads.load_state_dict(checkpoint["heads_state"])
    loader = DataLoader(data, batch_size=a.batch_size, shuffle=True, num_workers=a.num_workers,
                        collate_fn=collate, pin_memory=dev.type == "cuda")
    feature_hashes = {pid: hashlib.sha256((Path(a.processed_dir) / f"{pid}.pt").read_bytes()).hexdigest() for pid in data.ids}
    dataset_digest = hashlib.sha256(json.dumps(feature_hashes, sort_keys=True).encode()).hexdigest()
    if a.input_checkpoint and checkpoint["protocol"].get("features_sha256") not in (None, dataset_digest):
        raise ValueError("Preprocessed features changed between stages")
    (out / "data_manifest.json").write_text(json.dumps(feature_hashes, indent=2))
    protocol = {"scope": "all_PRA310_structures" if len(data) == 310 and Path(a.csv).name == "PRA310.csv" else "custom_structure_pool",
                "uses_affinity_labels": False, "encoder_updated_during_this_pretraining": False,
                "encoder_initialization": initialization, "structure_ids": data.ids,
                "features_sha256": dataset_digest,
                "csv_sha256": hashlib.sha256(Path(a.csv).read_bytes()).hexdigest(),
                "smoke_test": a.max_samples is not None or a.max_batches is not None or (a.input_checkpoint is not None and checkpoint["protocol"].get("smoke_test", False)),
                "evaluation_note": "All-PRA310 structural pretraining is transductive for downstream overlapping folds; not independent held-out pretraining."}
    (out / "config.json").write_text(json.dumps({"args": vars(a), "protocol": protocol,
         "runtime": {"python": sys.version, "torch": str(torch.__version__), "platform": platform.platform(), "device": str(dev)}}, indent=2))
    print(json.dumps({"device": str(dev), "structures": len(data), "stages": stages, "initialization": initialization}), flush=True)
    fixed = {k: v.detach().clone() for k, v in model.state_dict().items() if "_vq." not in k}
    for stage in stages:
        params = set_stage(model, heads, stage)
        vq = getattr(model, stage + "_vq")
        pool = None
        for n, (pb, rb, _, _) in enumerate(loader):
            h, valid, _ = encode_corrupted(model, stage, move(pb, dev), move(rb, dev), a.mask_ratio, a.noise_std)
            pool = feature_pool(pool, h[valid])
            if n + 1 >= a.init_batches:
                break
        print(json.dumps({"stage": stage, "initialization_tokens": len(pool), "codebook_size": a.codebook_size,
                          "initialization_has_fewer_tokens_than_codes": len(pool) < a.codebook_size}), flush=True)
        vq.initialize(pool)
        opt = torch.optim.Adam(params, lr=a.lr)
        dead_epochs = torch.zeros(a.codebook_size, dtype=torch.long, device=dev)
        for epoch in range(1, a.epochs + 1):
            counts = torch.zeros(a.codebook_size, dtype=torch.long, device=dev)
            logs, seen_ids = [], []
            for n, (pb, rb, _, meta) in enumerate(loader):
                opt.zero_grad(set_to_none=True)
                loss, stats, ids, features = pretrain_step(model, heads, stage, move(pb, dev), move(rb, dev),
                                       a.mask_ratio, a.noise_std, a.vq_weight, a.max_pairs)
                if not torch.isfinite(loss):
                    raise FloatingPointError(f"Nonfinite {stage} loss at epoch {epoch}")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
                opt.step()
                counts += torch.bincount(ids[ids >= 0], minlength=a.codebook_size)
                pool = feature_pool(pool, features)
                logs.append(stats)
                seen_ids.extend(meta["pdb"])
                if a.max_batches and n + 1 >= a.max_batches:
                    break
            dead_epochs = torch.where(counts == 0, dead_epochs + 1, torch.zeros_like(dead_epochs))
            resets = 0
            if a.dead_patience and epoch < a.epochs:
                dead = dead_epochs >= a.dead_patience
                resets = vq.reset_dead(dead, pool, opt)
                dead_epochs[dead] = 0
            row = {"stage": stage, "epoch": epoch, **{k: float(np.mean([r[k] for r in logs])) for k in logs[0]},
                   **usage_statistics(counts), "dead_codes_reset": resets, "structures_seen": len(set(seen_ids)),
                   "batches": len(logs), "statistics_timing": "assignments_during_epoch_before_any_reset"}
            with (out / "history.jsonl").open("a") as f:
                f.write(json.dumps(row) + "\n")
            print(json.dumps(row), flush=True)
            # Exact verification: no encoder, joint projection or affinity-head changes.
            if any(not torch.equal(v, model.state_dict()[k]) for k, v in fixed.items()):
                raise AssertionError("Frozen backbone changed during codebook pretraining")
            checkpoint = {"format": FORMAT, "model_args": model.model_args,
                          "backbone_state": backbone_state(model),
                          "heads_state": {k: v.detach().cpu() for k, v in heads.state_dict().items()},
                          "completed_stages": completed + ([stage] if epoch == a.epochs else []),
                          "stage": stage, "epoch": epoch, "protocol": protocol,
                          "pretrain_args": vars(a), "frozen_backbone_verified": True}
            torch.save(checkpoint, out / f"{stage}.pt")
        completed.append(stage)
    if set(completed) == set(STAGES):
        torch.save(checkpoint, out / "pretrained_codebooks.pt")
    print(f"Saved to {out}", flush=True)


if __name__ == "__main__":
    main()
