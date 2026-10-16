#!/usr/bin/env python3
"""Small deterministic U-Net smoke test for CPU, MPS, or CUDA."""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path

import torch
from torch import nn


class TinyUNet(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(1, 8, 3, padding=1), nn.ReLU(),
            nn.Conv2d(8, 8, 3, padding=1), nn.ReLU(),
        )
        self.decoder = nn.Sequential(
            nn.Conv2d(8, 8, 3, padding=1), nn.ReLU(), nn.Conv2d(8, 1, 1)
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decoder(self.encoder(x))


def choose_device(requested: str) -> torch.device:
    if requested == "cpu":
        return torch.device("cpu")
    if requested == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but torch.cuda.is_available() is false")
        return torch.device("cuda")
    if requested == "mps":
        if not torch.backends.mps.is_available():
            raise RuntimeError("MPS requested but torch.backends.mps.is_available() is false")
        return torch.device("mps")
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def synthetic_batch(device: torch.device) -> tuple[torch.Tensor, torch.Tensor]:
    torch.manual_seed(7)
    size = 32
    y, x = torch.meshgrid(
        torch.arange(size, device=device), torch.arange(size, device=device), indexing="ij"
    )
    mask = (((x - 16) ** 2 + (y - 16) ** 2) < 64).float()
    mask = mask.expand(2, 1, size, size).clone()
    image = (mask * 0.8 + torch.rand_like(mask) * 0.2).float()
    return image, mask


def run(device: torch.device, checkpoint: Path) -> dict[str, object]:
    torch.manual_seed(7)
    model = TinyUNet().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-2)
    loss_fn = nn.BCEWithLogitsLoss()
    image, target = synthetic_batch(device)
    before = [parameter.detach().clone() for parameter in model.parameters()]
    optimizer.zero_grad(set_to_none=True)
    logits = model(image)
    loss = loss_fn(logits, target)
    if not torch.isfinite(loss):
        raise RuntimeError(f"non-finite loss: {loss.item()}")
    loss.backward()
    gradients = [p.grad for p in model.parameters() if p.grad is not None]
    if not gradients or not all(torch.isfinite(g).all().item() for g in gradients):
        raise RuntimeError("missing or non-finite gradients")
    optimizer.step()
    changed = any(not torch.equal(old, new.detach()) for old, new in zip(before, model.parameters()))
    if not changed:
        raise RuntimeError("optimizer did not change model parameters")
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), checkpoint)
    restored = TinyUNet().to(device)
    restored.load_state_dict(torch.load(checkpoint, map_location=device, weights_only=True))
    with torch.no_grad():
        restored_logits = restored(image)
    if restored_logits.shape != logits.shape:
        raise RuntimeError("reloaded model output shape changed")
    return {
        "status": "通过", "device": str(device), "torch": torch.__version__,
        "input_shape": list(image.shape), "output_shape": list(logits.shape),
        "loss": float(loss.detach().cpu()), "gradient_tensors": len(gradients),
        "parameters_changed": changed, "checkpoint": str(checkpoint),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=("auto", "cpu", "mps", "cuda"), default="auto")
    parser.add_argument("--checkpoint", type=Path, default=None)
    args = parser.parse_args()
    temporary = args.checkpoint is None
    checkpoint = args.checkpoint or Path(tempfile.mkstemp(prefix="unet-smoke-", suffix=".pt")[1])
    try:
        print(json.dumps(run(choose_device(args.device), checkpoint), ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "失败", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False, indent=2))
        return 1
    finally:
        if temporary:
            try:
                os.unlink(checkpoint)
            except FileNotFoundError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
