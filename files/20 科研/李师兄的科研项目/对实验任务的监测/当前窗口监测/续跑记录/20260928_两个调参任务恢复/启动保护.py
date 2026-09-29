#!/usr/bin/env python3
"""Run an unchanged tuner with an idle-GPU gate and a separately labelled 300-epoch study."""
import json, os, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "recovery_manifest.json").read_text())
CODE = Path(MANIFEST["code_dir"])

def wait_for_gpu(uuid):
    announced = False
    last_notice = 0.0
    while True:
        result = subprocess.run(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15, check=True)
        others = []
        for line in result.stdout.splitlines():
            fields = [v.strip() for v in line.split(",")]
            if len(fields) == 2 and fields[0] == uuid and int(fields[1]) != os.getpid():
                others.append(int(fields[1]))
        if not others:
            if announced:
                print("GPU gate: competing processes have exited; proceeding.", flush=True)
            return
        now = time.monotonic()
        if not announced or now - last_notice >= 300:
            print(f"GPU gate: waiting for {uuid}; other compute PIDs={others}. No training attempt is started.", flush=True)
            announced = True
            last_notice = now
        time.sleep(10)

if __name__ == "__main__":
    metric = sys.argv[1]
    spec = MANIFEST["workers"][metric]
    os.environ["CUDA_VISIBLE_DEVICES"] = spec["gpu_uuid"]
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    wait_for_gpu(spec["gpu_uuid"])
    sys.path.insert(0, str(CODE))
    import tune_optuna as tuner
    original_preflight = tuner.preflight
    original_child = tuner.run_child

    def verified_preflight(args):
        feature_hash = original_preflight(args)
        reference = spec["source_protocol"]
        if feature_hash != reference["features_sha256"]:
            raise RuntimeError("Feature fingerprint changed from source study")
        for name in ["csv", "pretrained"]:
            if tuner.digest(getattr(args, name)) != reference[name + "_sha256"]:
                raise RuntimeError(f"{name} fingerprint changed from source study")
        for name, expected in MANIFEST["code_sha256"].items():
            if tuner.digest(CODE / name) != expected:
                raise RuntimeError(f"Reviewed code changed: {name}")
        print("Verified source data, pretrained weights and reviewed code fingerprints.", flush=True)
        return feature_hash

    def guarded_child(command, env, log_path):
        wait_for_gpu(spec["gpu_uuid"])
        return original_child(command, env, log_path)

    tuner.preflight = verified_preflight
    tuner.run_child = guarded_child
    sys.argv = [str(CODE / "tune_optuna.py"), *spec["arguments"]]
    tuner.main()
