"""Track coherent metric rows and checkpoints for independent val criteria."""
import json
from pathlib import Path

import numpy as np
import torch

METRICS = ("mse", "rmse", "mae", "scc", "pcc")


class ValidationSelections:
    def __init__(self, directory, correlation_mode):
        if correlation_mode not in ("min", "max"):
            raise ValueError("correlation_mode must be min or max")
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.directions = dict(mse="min", rmse="min", scc=correlation_mode, pcc=correlation_mode)
        self.records = {}

    def update(self, epoch, train_metrics, val_metrics, model, model_args, train_args):
        improved = []
        for metric, direction in self.directions.items():
            value = val_metrics[metric]
            if not np.isfinite(value):
                continue
            previous = self.records.get(metric)
            if previous is not None:
                old = previous["val"][metric]
                # Strict improvement; ties keep the earliest epoch.
                if not (value < old if direction == "min" else value > old):
                    continue
            record = dict(selection=metric, direction=direction, epoch=epoch,
                          train=dict(train_metrics), val=dict(val_metrics))
            self.records[metric] = record
            torch.save(dict(model={k: v.detach().cpu().clone() for k, v in model.state_dict().items()},
                            model_args=model_args, train_args=train_args, **record),
                       self.directory / f"best_val_{metric}.pt")
            improved.append(metric)
        if improved:
            self.write_records()
        return improved

    def write_records(self):
        report = {metric: self.records.get(metric, {
            "selection": metric, "direction": direction,
            "status": "no finite validation value", "epoch": None,
        }) for metric, direction in self.directions.items()}
        (self.directory / "best_val_metrics.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8")


def summarize_selections(rows):
    result = {}
    for selection in ("mse", "rmse", "scc", "pcc"):
        selected = [r for r in rows if r["selection"] == selection]
        entry = {"folds_with_finite_selection": len(selected),
                 "folds": [int(r["fold"]) for r in selected],
                 "epochs": [int(r["epoch"]) for r in selected]}
        for key in METRICS:
            values = np.asarray([r["val_" + key] for r in selected], dtype=float)
            finite = values[np.isfinite(values)]
            entry[key] = dict(mean=float(finite.mean()) if len(finite) else None,
                              std=float(finite.std()) if len(finite) else None,
                              n_finite=int(len(finite)),
                              values=values.tolist())
        result[selection] = entry
    return result
