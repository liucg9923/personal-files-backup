#!/usr/bin/env python3
"""Generate a metadata-only manifest for the canonical BUS-UCLM tree.

The script never copies image or mask bytes. It records counts, byte totals,
file-name matching, group candidates, and hashes for provenance auditing.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def group_key(stem: str) -> str:
    return re.sub(r"_\d+$", "", stem)


def file_inventory(directory: Path) -> tuple[list[Path], int]:
    files = sorted(p for p in directory.glob("*.png") if p.is_file())
    return files, sum(p.stat().st_size for p in files)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-root", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    control_root = args.control_root.resolve()
    data_root = args.data_root.resolve()
    images_dir = data_root / "images"
    masks_dir = data_root / "masks"
    info_csv = data_root / "INFO.csv"

    images, image_bytes = file_inventory(images_dir)
    masks, mask_bytes = file_inventory(masks_dir)
    image_stems = {p.stem for p in images}
    mask_stems = {p.stem for p in masks}
    groups = Counter(group_key(stem) for stem in sorted(image_stems & mask_stems))

    labels = Counter()
    with info_csv.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        for row in reader:
            if row.get("Label"):
                labels[row["Label"]] += 1

    code_root = data_root.parent
    code_hashes = {}
    train_py = code_root / "train.py"
    if train_py.exists():
        code_hashes["train.py"] = sha256(train_py)
    model_hashes = {}
    models_dir = code_root / "models"
    for path in sorted(models_dir.rglob("*.py")) if models_dir.exists() else []:
        model_hashes[str(path.relative_to(code_root))] = sha256(path)

    git_commit = None
    try:
        result = subprocess.run(
            ["git", "-C", str(code_root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
        git_commit = result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        pass

    relative_data_root = Path("..") / data_root.parent.name / data_root.name
    manifest = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "canonical": {
            "name": "BUS-UCLM",
            "path_kind": "relative_sibling",
            "path": str(relative_data_root),
            "resolved_path_for_audit": "<local canonical data root; supplied at generation time>",
            "images": "images",
            "masks": "masks",
            "info_csv": "INFO.csv",
        },
        "inventory": {
            "image_count": len(images),
            "mask_count": len(masks),
            "matched_stems": len(image_stems & mask_stems),
            "images_without_masks": sorted(image_stems - mask_stems),
            "masks_without_images": sorted(mask_stems - image_stems),
            "image_bytes": image_bytes,
            "mask_bytes": mask_bytes,
            "prefix_group_count": len(groups),
            "prefix_group_sizes": dict(sorted(groups.items())),
            "label_counts_from_info_csv": dict(sorted(labels.items())),
            "info_csv_sha256": sha256(info_csv),
        },
        "code_snapshot": {
            "root": "../rufangchaoshengtxfg",
            "git_commit": git_commit,
            "sha256": code_hashes,
            "models_sha256": model_hashes,
        },
        "policy": {
            "raw_data_not_committed": True,
            "results_not_claimed_as_validated": True,
            "split_method": "group_by_filename_prefix_pending_validation",
        },
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "image_count": len(images),
        "mask_count": len(masks),
        "matched_stems": len(image_stems & mask_stems),
        "prefix_group_count": len(groups),
        "info_csv_sha256": manifest["inventory"]["info_csv_sha256"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
