#!/usr/bin/env python3
"""Read-only environment report for the D2L and segmentation workspaces."""

from __future__ import annotations

import importlib.util
from importlib.metadata import PackageNotFoundError, version as package_version
import json
import platform
import shutil
import socket
import subprocess
import sys
from pathlib import Path


def version_of(module_name: str) -> str | None:
    # Prefer package metadata so importing packages such as albumentations or
    # MLflow cannot trigger network checks or agent hints during an audit.
    package_name = {"PIL": "Pillow", "cv2": "opencv-python", "sklearn": "scikit-learn"}.get(
        module_name, module_name
    )
    try:
        return package_version(package_name)
    except PackageNotFoundError:
        pass
    try:
        module = __import__(module_name)
    except Exception:
        return None
    return getattr(module, "__version__", None) or "installed"


def command_output(command: list[str]) -> str | None:
    try:
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    output = (result.stdout or result.stderr).strip()
    return output or None


def main() -> int:
    report: dict[str, object] = {
        "host": socket.gethostname(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "cwd": str(Path.cwd()),
        "disk": shutil.disk_usage(Path.cwd())._asdict(),
        "modules": {
            name: version_of(name)
            for name in (
                "torch", "torchvision", "numpy", "pandas", "scipy", "matplotlib",
                "PIL", "cv2", "sklearn", "skimage", "yaml", "tqdm", "jupyterlab",
                "d2l", "albumentations", "tensorboard", "timm", "einops", "monai", "mlflow",
            )
        },
        "module_specs": {
            name: bool(importlib.util.find_spec(name))
            for name in ("torch", "torchvision", "d2l", "jupyterlab", "monai", "mlflow")
        },
        "nvidia_smi": command_output([
            "nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"
        ]),
    }

    try:
        import torch

        report["torch"] = {
            "version": torch.__version__,
            "cuda_available": bool(torch.cuda.is_available()),
            "cuda_runtime": torch.version.cuda,
            "cuda_device_count": torch.cuda.device_count(),
            "mps_built": bool(torch.backends.mps.is_built()),
            "mps_available": bool(torch.backends.mps.is_available()),
        }
    except Exception as exc:
        report["torch_error"] = f"{type(exc).__name__}: {exc}"

    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
