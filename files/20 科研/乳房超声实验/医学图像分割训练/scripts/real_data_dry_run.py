#!/usr/bin/env python3
"""Read a few canonical BUS-UCLM pairs and run one synthetic-scale step.

This is a pipeline check only. It does not train a research model, save
weights, compute paper metrics, or modify the dataset.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import torch
from torch import nn
from torch.nn import functional as F

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research_env.runtime import device_summary, select_device


class TinySegmentationNet(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.layers = nn.Sequential(
            nn.Conv2d(1, 8, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.Conv2d(8, 1, kernel_size=1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.layers(x)


def load_pair(data_root: Path, filename: str, size: int) -> tuple[torch.Tensor, torch.Tensor]:
    image_path = data_root / "images" / filename
    mask_path = data_root / "masks" / filename
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if image is None or mask is None:
        raise FileNotFoundError(f"could not read pair: {filename}")
    image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
    mask = cv2.resize(mask, (size, size), interpolation=cv2.INTER_NEAREST)
    image_tensor = torch.from_numpy(image).float().div_(255).unsqueeze(0)
    mask_tensor = (torch.from_numpy(mask).float().div_(255) > 0.5).float().unsqueeze(0)
    return image_tensor, mask_tensor


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--split-manifest", type=Path, required=True)
    parser.add_argument("--device", choices=["auto", "cpu", "mps", "cuda"], default="auto")
    parser.add_argument("--samples", type=int, default=4)
    parser.add_argument("--size", type=int, default=64)
    args = parser.parse_args()
    data_root = args.data_root.resolve()
    manifest = json.loads(args.split_manifest.read_text(encoding="utf-8"))
    filenames = manifest["images"]["train"][: args.samples]
    if not filenames:
        raise SystemExit("split manifest has no train images")

    images, masks = zip(*(load_pair(data_root, name, args.size) for name in filenames))
    device = select_device(args.device)
    x = torch.stack(images).to(device)
    y = torch.stack(masks).to(device)
    model = TinySegmentationNet().to(device)
    optimizer = torch.optim.SGD(model.parameters(), lr=0.01)
    optimizer.zero_grad(set_to_none=True)
    logits = model(x)
    loss = F.binary_cross_entropy_with_logits(logits, y)
    loss.backward()
    optimizer.step()
    result = {
        "status": "passed",
        "purpose": "real_data_pipeline_dry_run",
        "data_root": str(data_root),
        "samples": len(filenames),
        "input_shape": list(x.shape),
        "output_shape": list(logits.shape),
        "loss": float(loss.detach().cpu()),
        "device": device_summary(device),
        "weights_saved": False,
        "paper_metrics_computed": False,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
