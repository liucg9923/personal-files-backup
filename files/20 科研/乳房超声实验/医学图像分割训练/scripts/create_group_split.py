#!/usr/bin/env python3
"""Create a deterministic candidate split using filename-prefix groups.

The prefix is only a grouping candidate. The output explicitly records that
the split still needs confirmation against the dataset's true patient key.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


def group_key(stem: str) -> str:
    return re.sub(r"_\d+$", "", stem)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261017)
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--val-ratio", type=float, default=0.15)
    args = parser.parse_args()
    if not 0 < args.train_ratio < 1 or not 0 < args.val_ratio < 1:
        raise SystemExit("ratios must be between 0 and 1")
    if args.train_ratio + args.val_ratio >= 1:
        raise SystemExit("train_ratio + val_ratio must be less than 1")

    data_root = args.data_root.resolve()
    image_paths = sorted((data_root / "images").glob("*.png"))
    groups: dict[str, list[str]] = defaultdict(list)
    for image_path in image_paths:
        groups[group_key(image_path.stem)].append(image_path.name)

    labels_by_image: dict[str, str] = {}
    info_csv = data_root / "INFO.csv"
    with info_csv.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle, delimiter=";"):
            labels_by_image[row["Image"]] = row.get("Label", "")

    ordered_groups = sorted(
        groups,
        key=lambda value: hashlib.sha256(f"{args.seed}:{value}".encode()).hexdigest(),
    )
    n = len(ordered_groups)
    train_end = round(n * args.train_ratio)
    val_end = round(n * (args.train_ratio + args.val_ratio))
    split_groups = {
        "train": ordered_groups[:train_end],
        "validation": ordered_groups[train_end:val_end],
        "test": ordered_groups[val_end:],
    }

    split_images: dict[str, list[str]] = {}
    split_label_counts: dict[str, dict[str, int]] = {}
    for split, split_group_names in split_groups.items():
        names = sorted(name for group in split_group_names for name in groups[group])
        split_images[split] = names
        counts = Counter(labels_by_image.get(name, "") for name in names)
        split_label_counts[split] = dict(sorted(counts.items()))

    output = {
        "schema_version": 1,
        "status": "candidate_requires_patient_id_validation",
        "method": "deterministic_hash_of_filename_prefix_candidate",
        "seed": args.seed,
        "ratios_requested": {
            "train": args.train_ratio,
            "validation": args.val_ratio,
            "test": 1 - args.train_ratio - args.val_ratio,
        },
        # Keep the manifest portable and avoid publishing the user's absolute
        # home path. The training entrypoint receives the data root explicitly.
        "data_root": "../rufangchaoshengtxfg/BUS-UCLM",
        "group_key": "filename stem with trailing _digits removed",
        "groups": split_groups,
        "image_counts": {key: len(value) for key, value in split_images.items()},
        "label_counts": split_label_counts,
        "images": split_images,
        "policy": {
            "patient_level_verified": False,
            "do_not_claim_as_independent_test_until_verified": True,
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "group_counts": {key: len(value) for key, value in split_groups.items()},
        "image_counts": output["image_counts"],
        "status": output["status"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
