#!/usr/bin/env python3
"""Export a completed run into LaTeX-friendly metadata and metric tables."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import tempfile
from pathlib import Path


# macOS exposes private temporary directories through these stable system
# aliases. They are safe to traverse; user-created symlinks remain rejected.
_SYSTEM_SYMLINK_ALIASES = {Path("/tmp"), Path("/var")}


def read_json(path: Path) -> dict:
    path = reject_symlink_components(path, "run artifact")
    if not path.is_file():
        raise FileNotFoundError(f"run artifact does not exist: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def redact_local_paths(payload: dict) -> dict:
    """Remove host-specific paths before an export is copied to a paper repo."""

    safe = dict(payload)
    for key in ("data_root", "split_manifest", "work_dir", "mlflow_tracking_dir"):
        value = safe.get(key)
        if value:
            safe[key] = Path(str(value)).name
    return safe


def latex_escape(value: object) -> str:
    text = str(value)
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "_": r"\_",
        "#": r"\#",
        "{": r"\{",
        "}": r"\}",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text


def reject_symlink_components(path: Path, label: str) -> Path:
    """Reject symlinked path components before reading or writing artifacts."""

    absolute = Path(os.path.abspath(path))
    for component in (absolute, *absolute.parents):
        if component.is_symlink() and component not in _SYSTEM_SYMLINK_ALIASES:
            raise ValueError(f"{label} contains a symbolic link: {component}")
    return absolute


def prepare_directory(path: Path, label: str, create: bool = False) -> Path:
    path = reject_symlink_components(path, label)
    if path.exists():
        if not path.is_dir():
            raise NotADirectoryError(f"{label} is not a directory: {path}")
    elif create:
        path.mkdir(parents=True, exist_ok=True)
        path = reject_symlink_components(path, label)
    else:
        raise FileNotFoundError(f"{label} does not exist: {path}")
    return path


def atomic_write_text(path: Path, text: str, label: str) -> None:
    """Write text without following a pre-existing symlink or partial overwrite."""

    path = reject_symlink_components(path, label)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    run_dir = prepare_directory(args.run_dir, "run directory")
    output_dir = prepare_directory(args.output_dir, "output directory", create=True)

    summary = read_json(run_dir / "run_summary.json")
    test_metrics = read_json(run_dir / "test_metrics.json")
    history = read_json(run_dir / "history.json")
    config = read_json(run_dir / "config.json")

    rows = [
        ("device", summary["device"]["selected"]),
        ("network", summary["network"]),
        ("best_epoch", summary["best_epoch"]),
        ("selection_split", summary["selection_split"]),
        ("selection_metric", summary["selection_metric"]),
        ("best_validation_loss", summary["best_validation_loss"]),
        ("test_loss", test_metrics["loss"]),
        ("test_dice_micro", test_metrics["dice_micro"]),
        ("test_dice_macro", test_metrics["dice_macro"]),
        ("test_foreground_dice", summary["test_foreground_dice"]),
        ("test_iou_macro", test_metrics["iou_macro"]),
        ("test_auc_roc_macro", test_metrics["auc_roc_macro"]),
    ]

    csv_buffer = io.StringIO(newline="")
    writer = csv.writer(csv_buffer)
    writer.writerow(["metric", "value"])
    writer.writerows(rows)
    atomic_write_text(output_dir / "metrics_table.csv", csv_buffer.getvalue(), "metrics CSV output")

    tex_lines = [
        "% Generated from an explicit local run directory.",
        "\\begin{tabular}{lr}",
        "\\toprule",
        "Metric & Value\\\\",
        "\\midrule",
    ]
    for metric, value in rows:
        if isinstance(value, float):
            rendered = f"{value:.6f}"
        else:
            rendered = latex_escape(value)
        tex_lines.append(f"{latex_escape(metric)} & {rendered}\\\\")
    tex_lines.extend(["\\bottomrule", "\\end{tabular}", ""])
    atomic_write_text(output_dir / "metrics_table.tex", "\n".join(tex_lines), "metrics LaTeX output")

    mlflow_run_id = summary.get("mlflow_run_id") or "unknown"
    public_summary = redact_local_paths(summary)
    public_config = redact_local_paths(config)
    metadata = {
        "mlflow_run_id": mlflow_run_id,
        "source_run_dir": run_dir.name,
        "summary": public_summary,
        "config": public_config,
        "history_epochs": len(history),
        "source_files": sorted(path.name for path in run_dir.iterdir() if path.is_file()),
        "paper_ready": False,
        "note": "DEMO/export validation only; patient-level split and scientific validity are not confirmed.",
    }
    atomic_write_text(
        output_dir / "run_manifest.json",
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        "run manifest output",
    )
    atomic_write_text(
        output_dir / "run_metadata.tex",
        "\\newcommand{\\RunDevice}{" + latex_escape(summary["device"]["selected"]) + "}\n"
        "\\newcommand{\\RunNetwork}{" + latex_escape(summary["network"]) + "}\n"
        "\\newcommand{\\RunBestEpoch}{" + latex_escape(summary["best_epoch"]) + "}\n"
        "\\newcommand{\\RunId}{" + latex_escape(mlflow_run_id) + "}\n"
        "\\newcommand{\\RunSelection}{validation loss}\n",
        "run metadata LaTeX output",
    )
    print(json.dumps({"status": "passed", "output_dir": str(output_dir), "rows": len(rows)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
