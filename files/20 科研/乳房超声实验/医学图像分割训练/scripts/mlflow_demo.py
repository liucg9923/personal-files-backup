#!/usr/bin/env python3
"""Run a tiny synthetic MLflow DEMO without touching medical data.

The run is intentionally marked as DEMO and writes only to the local tracking
directory supplied by the caller. It is a tracking smoke test, not a research
result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import mlflow
import torch

# Make the control workspace importable when this file is executed directly.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research_env.runtime import device_summary, select_device


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tracking-dir", type=Path, required=True)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "mps", "cuda"])
    args = parser.parse_args()

    device = select_device(args.device)
    if args.tracking_dir.exists() and args.tracking_dir.is_symlink():
        raise ValueError("tracking_dir must not be a symbolic link")
    args.tracking_dir.mkdir(parents=True, exist_ok=True)
    # MLflow 3's file-store backend is in maintenance mode. Use a local
    # SQLite tracking database while keeping artifacts under the ignored
    # tracking directory.
    db_path = args.tracking_dir / "mlflow.db"
    mlflow.set_tracking_uri(f"sqlite:///{db_path.resolve()}")
    from mlflow.tracking import MlflowClient

    client = MlflowClient()
    artifact_location = (args.tracking_dir / "artifacts").resolve().as_uri()
    experiment_name = "medical-segmentation-demo"
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        client.create_experiment(experiment_name, artifact_location=artifact_location)
    elif experiment.artifact_location != artifact_location:
        suffix = hashlib.sha256(str(args.tracking_dir.resolve()).encode()).hexdigest()[:8]
        experiment_name = f"{experiment_name}-local-{suffix}"
        local_experiment = client.get_experiment_by_name(experiment_name)
        if local_experiment is None:
            client.create_experiment(experiment_name, artifact_location=artifact_location)
        elif local_experiment.artifact_location != artifact_location:
            raise RuntimeError(
                f"MLflow experiment {experiment_name!r} has an unexpected artifact location"
            )
    mlflow.set_experiment(experiment_name)

    torch.manual_seed(20261017)
    x = torch.linspace(-1, 1, 32, device=device).unsqueeze(1)
    y = 2 * x + 1
    model = torch.nn.Linear(1, 1).to(device)
    optimizer = torch.optim.SGD(model.parameters(), lr=0.1)

    with mlflow.start_run(run_name="DEMO-synthetic-device-smoke") as run:
        mlflow.set_tags({"run_type": "DEMO", "data": "synthetic", "validated_result": "false"})
        mlflow.log_params({"seed": 20261017, "steps": 3, "device_requested": args.device})
        mlflow.log_dict(device_summary(device), "device_summary.json")
        losses: list[float] = []
        for step in range(3):
            optimizer.zero_grad(set_to_none=True)
            loss = torch.nn.functional.mse_loss(model(x), y)
            loss.backward()
            optimizer.step()
            value = float(loss.detach().cpu())
            losses.append(value)
            mlflow.log_metric("synthetic_mse", value, step=step)
        summary = {
            "run_id": run.info.run_id,
            "experiment_id": run.info.experiment_id,
            "device": str(device),
            "loss_first": losses[0],
            "loss_last": losses[-1],
            "demo_only": True,
        }
        mlflow.log_dict(summary, "demo_summary.json")
        print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
