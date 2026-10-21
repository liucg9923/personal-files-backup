"""Reproducible BUS-UCLM foreground segmentation training entrypoint.

This file deliberately separates train/validation/test data. The candidate
split manifest is validated before any batch is read; validation loss selects
the checkpoint, and the test split is evaluated once after the best checkpoint
is restored. The old CUDA-only script was backed up before this replacement.

Examples (run from this directory)::

    ./.venv-research/bin/python train.py --dry-run --device mps
    ./.venv-research/bin/python train.py --network efficientvim --device cuda \
        --split-manifest ../医学图像分割训练/research_env/manifests/candidate_group_split_2026-10-17.json
"""

from __future__ import annotations

import argparse
import atexit
import contextlib
import hashlib
import json
import os
import random
import re
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from tqdm import tqdm

from models.egeunet import EGEUNet
from models.efficientvimggg import EfficientViMSeg
from models.maskunet import MaskUNet
from models.swinunet import SwinTransformerSys


def select_device(requested: str = "auto") -> torch.device:
    """Select CUDA, Apple MPS, or CPU without hard-coding one backend."""

    requested = requested.lower()
    if requested == "auto":
        if torch.cuda.is_available():
            return torch.device("cuda")
        if torch.backends.mps.is_available():
            return torch.device("mps")
        return torch.device("cpu")
    if requested == "cuda":
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but no CUDA device is available")
        return torch.device("cuda")
    if requested == "mps":
        if not torch.backends.mps.is_available():
            raise RuntimeError("MPS requested but is not available")
        return torch.device("mps")
    if requested == "cpu":
        return torch.device("cpu")
    raise ValueError(f"Unknown device: {requested}")


def device_summary(device: torch.device) -> dict[str, Any]:
    return {
        "selected": str(device),
        "cuda_available": bool(torch.cuda.is_available()),
        "cuda_device_count": int(torch.cuda.device_count()),
        "mps_built": bool(torch.backends.mps.is_built()),
        "mps_available": bool(torch.backends.mps.is_available()),
    }


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def autocast_context(device: torch.device, enabled: bool):
    """Use AMP only on CUDA; MPS/CPU remain in stable float32 mode."""

    if enabled and device.type == "cuda":
        return torch.autocast(device_type="cuda", dtype=torch.float16)
    return contextlib.nullcontext()


def make_grad_scaler(device: torch.device, enabled: bool):
    use_scaler = bool(enabled and device.type == "cuda")
    try:
        return torch.amp.GradScaler("cuda", enabled=use_scaler)
    except (AttributeError, TypeError):
        return torch.cuda.amp.GradScaler(enabled=use_scaler)


def segmentation_logits(output: Any) -> torch.Tensor:
    """Normalize model outputs, including EGE-UNet deep-supervision tuples."""

    if torch.is_tensor(output):
        return output
    if isinstance(output, (tuple, list)):
        tensors: list[torch.Tensor] = []
        for item in output:
            if torch.is_tensor(item):
                tensors.append(item)
            elif isinstance(item, (tuple, list)):
                tensors.extend(value for value in item if torch.is_tensor(value))
        if tensors:
            # EGE-UNet returns deep-supervision tensors followed by the final
            # logits tensor. Preserve model output order and select the final
            # tensor instead of a one-channel auxiliary prediction.
            return tensors[-1]
    raise TypeError(f"model returned unsupported output type: {type(output)!r}")


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def current_git_commit(path: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def git_dirty(path: Path) -> bool:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return True
    return bool(result.stdout.strip())


def source_snapshot_hash(source_root: Path) -> str:
    digest = hashlib.sha256()
    paths = [source_root / "train.py", *sorted((source_root / "models").glob("*.py"))]
    for path in paths:
        digest.update(str(path.relative_to(source_root)).encode())
        digest.update(sha256_file(path).encode())
    return digest.hexdigest()


def start_mlflow(config: "Config"):
    """Start optional local MLflow tracking without requiring credentials."""

    if not config.mlflow_enabled:
        return None
    import mlflow

    tracking_dir = config.mlflow_tracking_dir
    if tracking_dir is None:
        tracking_dir = config.split_manifest.parent.parent / "mlruns"
    tracking_dir.mkdir(parents=True, exist_ok=True)
    database = tracking_dir / "mlflow.db"
    mlflow.set_tracking_uri(f"sqlite:///{database.resolve()}")
    from mlflow.tracking import MlflowClient

    client = MlflowClient()
    artifact_location = (tracking_dir / "artifacts").resolve().as_uri()
    experiment_name = config.mlflow_experiment
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        client.create_experiment(experiment_name, artifact_location=artifact_location)
    elif experiment.artifact_location != artifact_location:
        suffix = hashlib.sha256(str(tracking_dir).encode()).hexdigest()[:8]
        experiment_name = f"{experiment_name}-local-{suffix}"
        local_experiment = client.get_experiment_by_name(experiment_name)
        if local_experiment is None:
            client.create_experiment(experiment_name, artifact_location=artifact_location)
        elif local_experiment.artifact_location != artifact_location:
            raise RuntimeError(
                f"MLflow experiment {experiment_name!r} has an unexpected artifact location"
            )
    mlflow.set_experiment(experiment_name)
    run = mlflow.start_run(run_name=config.run_name)
    config.mlflow_run_id = run.info.run_id
    # If validation or data loading fails after the run starts, do not leave
    # the local tracking record permanently marked RUNNING.
    atexit.register(lambda: mlflow.end_run() if mlflow.active_run() else None)
    mlflow.set_tags({
        "run_type": "DRY_RUN" if config.dry_run else "RESEARCH",
        "data": "BUS-UCLM",
        "patient_level_verified": "false",
        "selection_split": "validation",
    })
    mlflow.log_params({
        "network": config.network,
        "variant": config.variant,
        "device": str(config.device),
        "patch_size": config.patch_size,
        "batch_size": config.batch_size,
        "epochs_requested": config.epochs,
        "seed": config.seed,
        "split_manifest_sha256": sha256_file(config.split_manifest),
        "code_git_commit": current_git_commit(Path(__file__).resolve().parent) or "unknown",
        "code_git_dirty": str(git_dirty(Path(__file__).resolve().parent)),
        "source_snapshot_sha256": source_snapshot_hash(Path(__file__).resolve().parent),
        "candidate_split_allowed": str(config.allow_candidate_split),
        "info_csv_sha256": (
            sha256_file(config.data_root / "INFO.csv")
            if (config.data_root / "INFO.csv").is_file()
            else "missing"
        ),
    })
    return mlflow


def json_safe(value: Any) -> Any:
    """Convert NumPy scalars/containers into safe checkpoint primitives."""

    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value


def log_numeric_metrics(mlflow_module: Any, metrics: dict[str, Any], prefix: str, step: int) -> None:
    if mlflow_module is None:
        return
    for name, value in metrics.items():
        if isinstance(value, (int, float, np.integer, np.floating)) and np.isfinite(value):
            mlflow_module.log_metric(f"{prefix}_{name}", float(value), step=step)


def load_split_manifest(
    path: Path,
    image_dir: Path,
    mask_dir: Path,
    allow_candidate_split: bool = False,
) -> dict[str, list[str]]:
    """Load and fail closed on overlap, omissions, or missing masks."""

    payload = json.loads(path.read_text(encoding="utf-8"))
    candidate_split = payload.get("policy", {}).get("patient_level_verified") is not True
    if candidate_split:
        print(
            "WARNING: split manifest is a filename-prefix candidate; "
            "patient-level independence has not been verified."
        )
        if not allow_candidate_split:
            raise RuntimeError(
                "candidate split rejected for a formal run; use --allow-candidate-split "
                "only after explicitly accepting the data-provenance limitation"
            )
    raw = payload.get("images")
    if not isinstance(raw, dict):
        raise ValueError("split manifest must contain an images mapping")
    required = ("train", "validation", "test")
    splits: dict[str, list[str]] = {}
    for split in required:
        names = raw.get(split)
        if not isinstance(names, list) or not names:
            raise ValueError(f"split {split!r} is missing or empty")
        splits[split] = [str(name) for name in names]

    seen: set[str] = set()
    for split, names in splits.items():
        if len(names) != len(set(names)):
            raise ValueError(f"split {split!r} contains duplicate image names")
        overlap = seen.intersection(names)
        if overlap:
            raise ValueError(f"split overlap detected: {sorted(overlap)[:3]}")
        seen.update(names)

    actual_images = {path.name for path in image_dir.glob("*.png")}
    if seen != actual_images:
        missing = sorted(actual_images - seen)
        extra = sorted(seen - actual_images)
        raise ValueError(f"manifest does not cover image directory; missing={missing[:3]}, extra={extra[:3]}")

    for name in sorted(seen):
        stem = Path(name).stem
        candidates = [mask_dir / f"{stem}{suffix}" for suffix in (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")]
        if not any(path.exists() for path in candidates):
            raise FileNotFoundError(f"no mask found for {name}")
    return splits


class PairTransform:
    def __init__(self, target_size: int, train: bool, noise_prob: float = 0.01) -> None:
        self.target_size = target_size
        self.train = train
        self.noise_prob = noise_prob

    def __call__(self, image: np.ndarray, mask: np.ndarray) -> tuple[torch.Tensor, torch.Tensor]:
        if self.train:
            if random.random() < 0.5:
                image = np.flip(image, axis=1).copy()
                mask = np.flip(mask, axis=1).copy()
            if random.random() < 0.5:
                image = np.flip(image, axis=0).copy()
                mask = np.flip(mask, axis=0).copy()
            if random.random() < 0.5:
                rotations = random.randint(0, 3)
                image = np.rot90(image, rotations).copy()
                mask = np.rot90(mask, rotations).copy()
            if random.random() < self.noise_prob:
                noise = np.random.normal(0.0, 5.0, image.shape)
                image = np.clip(image.astype(np.float32) + noise, 0, 255).astype(np.uint8)

        height, width = image.shape[:2]
        scale = min(self.target_size / height, self.target_size / width)
        new_height = max(1, int(round(height * scale)))
        new_width = max(1, int(round(width * scale)))
        image = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_LINEAR)
        mask = cv2.resize(mask, (new_width, new_height), interpolation=cv2.INTER_NEAREST)

        pad_height = self.target_size - new_height
        pad_width = self.target_size - new_width
        top, bottom = pad_height // 2, pad_height - pad_height // 2
        left, right = pad_width // 2, pad_width - pad_width // 2
        image = cv2.copyMakeBorder(image, top, bottom, left, right, cv2.BORDER_CONSTANT, value=0)
        mask = cv2.copyMakeBorder(mask, top, bottom, left, right, cv2.BORDER_CONSTANT, value=0)
        if image.shape != (self.target_size, self.target_size) or mask.shape != (self.target_size, self.target_size):
            raise RuntimeError(f"unexpected transformed shapes: image={image.shape}, mask={mask.shape}")

        image_tensor = torch.from_numpy(image.copy()).float().div_(255.0).unsqueeze(0)
        mask_tensor = torch.from_numpy((mask > 127).astype(np.int64))
        return image_tensor, mask_tensor


class ForegroundDataset(Dataset):
    def __init__(
        self,
        image_dir: Path,
        mask_dir: Path,
        image_names: Iterable[str],
        transform: PairTransform,
    ) -> None:
        self.image_dir = image_dir
        self.mask_dir = mask_dir
        self.image_names = list(image_names)
        self.transform = transform

    def __len__(self) -> int:
        return len(self.image_names)

    def __getitem__(self, index: int) -> tuple[torch.Tensor, torch.Tensor]:
        image_name = self.image_names[index]
        stem = Path(image_name).stem
        mask_path = next(
            (
                self.mask_dir / f"{stem}{suffix}"
                for suffix in (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")
                if (self.mask_dir / f"{stem}{suffix}").exists()
            ),
            None,
        )
        if mask_path is None:
            raise FileNotFoundError(f"no mask found for {image_name}")
        image = cv2.imread(str(self.image_dir / image_name), cv2.IMREAD_GRAYSCALE)
        mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
        if image is None or mask is None:
            raise RuntimeError(f"failed to read image/mask pair: {image_name}")
        return self.transform(image, mask)


class MultiClassDiceCE(nn.Module):
    def __init__(self, num_classes: int = 2, dice_weight: float = 0.5, ce_weight: float = 0.5) -> None:
        super().__init__()
        self.num_classes = num_classes
        self.dice_weight = dice_weight
        self.ce_weight = ce_weight
        self.ce_loss = nn.CrossEntropyLoss()

    def forward(self, prediction: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
        target = target.squeeze(1) if target.dim() == 4 else target
        target = target.long().clamp(0, self.num_classes - 1)
        ce_loss = self.ce_loss(prediction, target)
        probabilities = torch.softmax(prediction, dim=1)
        one_hot = F.one_hot(target, num_classes=self.num_classes).permute(0, 3, 1, 2).float()
        dice_losses = []
        for class_index in range(self.num_classes):
            predicted = probabilities[:, class_index].reshape(-1)
            actual = one_hot[:, class_index].reshape(-1)
            intersection = (predicted * actual).sum()
            dice_losses.append(1 - (2 * intersection + 1e-7) / (predicted.sum() + actual.sum() + 1e-7))
        return self.ce_weight * ce_loss + self.dice_weight * torch.stack(dice_losses).mean()


def calculate_metrics(probabilities: np.ndarray, masks: np.ndarray, num_classes: int = 2) -> dict[str, Any]:
    probabilities = np.nan_to_num(probabilities, nan=0.0, posinf=0.0, neginf=0.0)
    masks = np.asarray(masks)
    if masks.ndim == 4:
        masks = masks.squeeze(1)
    predictions = np.argmax(probabilities, axis=1)
    y_true = np.clip(masks.reshape(-1), 0, num_classes - 1)
    y_pred = np.clip(predictions.reshape(-1), 0, num_classes - 1)
    cm = confusion_matrix(y_true, y_pred, labels=list(range(num_classes)))
    per_class: list[dict[str, float]] = []
    for class_index in range(num_classes):
        tp = float(cm[class_index, class_index])
        fp = float(cm[:, class_index].sum() - tp)
        fn = float(cm[class_index, :].sum() - tp)
        tn = float(cm.sum() - tp - fp - fn)
        recall = tp / (tp + fn) if tp + fn else 0.0
        specificity = tn / (tn + fp) if tn + fp else 0.0
        score = probabilities[:, class_index].reshape(-1)
        truth = (y_true == class_index).astype(np.int32)
        try:
            auc = float(roc_auc_score(truth, score)) if np.unique(truth).size > 1 else 0.0
            average_precision = float(average_precision_score(truth, score)) if np.unique(truth).size > 1 else 0.0
        except ValueError:
            auc, average_precision = 0.0, 0.0
        per_class.append({
            "accuracy": (tp + tn) / cm.sum() if cm.sum() else 0.0,
            "precision": tp / (tp + fp) if tp + fp else 0.0,
            "recall": recall,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
            "iou": tp / (tp + fp + fn) if tp + fp + fn else 0.0,
            "dice": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
            "balanced_accuracy": (recall + specificity) / 2,
            "auc_roc": auc,
            "avg_precision": average_precision,
        })

    total_tp = float(np.trace(cm))
    total_fp = float(cm.sum(axis=0).sum() - np.trace(cm))
    total_fn = float(cm.sum(axis=1).sum() - np.trace(cm))
    metrics: dict[str, Any] = {}
    for name in ("accuracy", "precision", "recall", "f1", "iou", "dice", "balanced_accuracy"):
        metrics[f"{name}_macro"] = float(np.mean([item[name] for item in per_class]))
    metrics.update({
        # For multiclass pixel metrics there is no single additive TN count.
        # Accuracy is therefore trace(CM)/N; balanced accuracy is reported
        # only as the one-vs-rest macro value above.
        "accuracy_micro": total_tp / cm.sum() if cm.sum() else 0.0,
        "precision_micro": total_tp / (total_tp + total_fp) if total_tp + total_fp else 0.0,
        "recall_micro": total_tp / (total_tp + total_fn) if total_tp + total_fn else 0.0,
        "f1_micro": 2 * total_tp / (2 * total_tp + total_fp + total_fn) if 2 * total_tp + total_fp + total_fn else 0.0,
        "iou_micro": total_tp / (total_tp + total_fp + total_fn) if total_tp + total_fp + total_fn else 0.0,
        "dice_micro": 2 * total_tp / (2 * total_tp + total_fp + total_fn) if 2 * total_tp + total_fp + total_fn else 0.0,
        "auc_roc_macro": float(np.mean([item["auc_roc"] for item in per_class])),
        "avg_precision_macro": float(np.mean([item["avg_precision"] for item in per_class])),
        "per_class_metrics": per_class,
        "confusion_matrix": cm.tolist(),
    })
    return metrics


@dataclass
class Config:
    data_root: Path
    split_manifest: Path
    network: str = "efficientvim"
    device_request: str = "auto"
    patch_size: int = 512
    batch_size: int = 4
    epochs: int = 200
    max_samples: int | None = None
    max_steps: int | None = None
    lr: float = 5e-4
    weight_decay: float = 1e-2
    seed: int = 42
    num_workers: int = 0
    amp: bool = True
    work_dir: Path = Path("results/refactored")
    dry_run: bool = False
    variant: str = "M4"
    mlflow_enabled: bool = False
    mlflow_tracking_dir: Path | None = None
    mlflow_experiment: str = "medical-segmentation"
    run_name: str | None = None
    allow_candidate_split: bool = False
    reuse_work_dir: bool = False
    mlflow_run_id: str | None = field(init=False, default=None)
    device: torch.device = field(init=False)

    def __post_init__(self) -> None:
        self.data_root = self.data_root.resolve()
        self.split_manifest = self.split_manifest.resolve()
        if self.mlflow_tracking_dir is not None:
            if self.mlflow_tracking_dir.exists() and self.mlflow_tracking_dir.is_symlink():
                raise ValueError("mlflow_tracking_dir must not be a symbolic link")
            self.mlflow_tracking_dir = self.mlflow_tracking_dir.resolve()
        if self.work_dir.exists() and self.work_dir.is_symlink():
            raise ValueError("work_dir must not be a symbolic link")
        self.device = select_device(self.device_request)
        for name in ("patch_size", "batch_size", "epochs"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        for name in ("max_samples", "max_steps"):
            value = getattr(self, name)
            if value is not None and value <= 0:
                raise ValueError(f"{name} must be positive when provided")
        if self.lr <= 0:
            raise ValueError("lr must be positive")
        if self.weight_decay < 0:
            raise ValueError("weight_decay must be non-negative")
        if self.num_workers < 0:
            raise ValueError("num_workers must be non-negative")
        if self.dry_run:
            self.allow_candidate_split = True
            self.patch_size = min(self.patch_size, 64)
            self.batch_size = min(self.batch_size, 2)
            self.epochs = min(self.epochs, 1)
            self.max_samples = min(self.max_samples or 4, 4)
            self.max_steps = min(self.max_steps or 1, 1)
            self.amp = False
            if self.work_dir == Path("results/refactored"):
                self.work_dir = Path(tempfile.mkdtemp(prefix="bus-uclm-dry-run-"))

    def to_json(self) -> dict[str, Any]:
        value = asdict(self)
        value["data_root"] = str(self.data_root)
        value["split_manifest"] = str(self.split_manifest)
        value["work_dir"] = str(self.work_dir)
        value["mlflow_tracking_dir"] = str(self.mlflow_tracking_dir) if self.mlflow_tracking_dir else None
        value["device"] = str(self.device)
        return value


def build_model(config: Config) -> nn.Module:
    model_config = {
        "num_classes": 2,
        "input_channels": 1,
        "c_list": [8, 16, 24, 32, 48, 64],
        "bridge": True,
        "gt_ds": True,
    }
    if config.network == "egeunet":
        return EGEUNet(**model_config)
    if config.network == "swinunet":
        return SwinTransformerSys(
            img_size=config.patch_size,
            patch_size=4,
            window_size=7,
            in_chans=1,
            num_classes=2,
        )
    if config.network == "maskunet":
        return MaskUNet(num_classes=2, input_channels=1, c_list=model_config["c_list"])
    if config.network == "efficientvim":
        return EfficientViMSeg(variant=config.variant, num_classes=2, in_chans=1)
    raise ValueError(f"unsupported network: {config.network}")


def make_loaders(config: Config, splits: dict[str, list[str]]) -> dict[str, DataLoader]:
    image_dir = config.data_root / "images"
    mask_dir = config.data_root / "masks"
    loaders: dict[str, DataLoader] = {}
    for split, names in splits.items():
        selected = names[: config.max_samples] if config.max_samples else names
        dataset = ForegroundDataset(
            image_dir,
            mask_dir,
            selected,
            PairTransform(config.patch_size, train=(split == "train")),
        )
        loaders[split] = DataLoader(
            dataset,
            batch_size=config.batch_size if split == "train" else 1,
            shuffle=(split == "train"),
            num_workers=config.num_workers,
            pin_memory=(config.device.type == "cuda"),
            drop_last=False,
        )
        print(f"{split}: {len(dataset)} samples")
    return loaders


def train_one_epoch(
    loader: DataLoader,
    model: nn.Module,
    criterion: nn.Module,
    optimizer: torch.optim.Optimizer,
    scaler: Any,
    config: Config,
    epoch: int,
) -> tuple[float, int]:
    model.train()
    losses: list[float] = []
    steps = 0
    for images, masks in tqdm(loader, desc=f"Train epoch {epoch}"):
        if config.max_steps is not None and steps >= config.max_steps:
            break
        images = images.to(config.device, dtype=torch.float32)
        masks = masks.to(config.device, dtype=torch.long)
        optimizer.zero_grad(set_to_none=True)
        with autocast_context(config.device, config.amp):
            output = segmentation_logits(model(images))
            loss = criterion(output, masks)
        if not torch.isfinite(loss):
            raise FloatingPointError(f"non-finite training loss at epoch {epoch}")
        if scaler.is_enabled():
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
        else:
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        losses.append(float(loss.detach().cpu()))
        steps += 1
    if not losses:
        raise RuntimeError("training loader produced no batches")
    return float(np.mean(losses)), steps


@torch.no_grad()
def evaluate(
    loader: DataLoader,
    model: nn.Module,
    criterion: nn.Module,
    config: Config,
    split: str,
) -> dict[str, Any]:
    model.eval()
    losses: list[float] = []
    probabilities: list[np.ndarray] = []
    masks: list[np.ndarray] = []
    for images, batch_masks in tqdm(loader, desc=f"Evaluate {split}"):
        images = images.to(config.device, dtype=torch.float32)
        batch_masks = batch_masks.to(config.device, dtype=torch.long)
        with autocast_context(config.device, config.amp):
            output = segmentation_logits(model(images))
            loss = criterion(output, batch_masks)
        if not torch.isfinite(loss):
            raise FloatingPointError(f"non-finite {split} loss")
        losses.append(float(loss.detach().cpu()))
        probabilities.append(torch.softmax(output, dim=1).cpu().numpy())
        masks.append(batch_masks.cpu().numpy())
    if not probabilities:
        raise RuntimeError(f"{split} loader produced no batches")
    metrics = calculate_metrics(np.concatenate(probabilities), np.concatenate(masks))
    metrics["loss"] = float(np.mean(losses))
    print(
        f"{split}: loss={metrics['loss']:.6f}, "
        f"foreground_dice={metrics['per_class_metrics'][1]['dice']:.6f}, "
        f"dice_micro={metrics['dice_micro']:.6f}"
    )
    return metrics


def save_checkpoint(
    path: Path,
    model: nn.Module,
    optimizer: torch.optim.Optimizer,
    scheduler: torch.optim.lr_scheduler.LRScheduler,
    scaler: Any,
    epoch: int,
    val_metrics: dict[str, Any],
    config: Config,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "scaler_state_dict": scaler.state_dict(),
            "selection_split": "validation",
            "selection_metric": "validation_loss",
            "validation_metrics": json_safe(val_metrics),
            "config": config.to_json(),
            "split_manifest_sha256": sha256_file(config.split_manifest),
        },
        path,
    )


def parse_args(argv: list[str] | None = None) -> Config:
    canonical_root = Path(__file__).resolve().parent
    control_root = canonical_root.parent / "医学图像分割训练"
    default_manifest = control_root / "research_env/manifests/candidate_group_split_2026-10-17.json"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=canonical_root / "BUS-UCLM")
    parser.add_argument("--split-manifest", type=Path, default=default_manifest)
    parser.add_argument("--network", choices=["egeunet", "swinunet", "maskunet", "efficientvim"], default="efficientvim")
    parser.add_argument("--variant", choices=["M1", "M2", "M3", "M4"], default="M4")
    parser.add_argument("--device", dest="device_request", choices=["auto", "cpu", "mps", "cuda"], default="auto")
    parser.add_argument("--patch-size", type=int, default=512)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--max-steps", type=int, default=None)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--work-dir", type=Path, default=Path("results/refactored"))
    parser.add_argument("--dry-run", action="store_true", help="one tiny epoch in a temporary directory")
    parser.add_argument("--mlflow", dest="mlflow_enabled", action="store_true", help="log this run to local MLflow")
    parser.add_argument("--mlflow-tracking-dir", type=Path, default=None)
    parser.add_argument("--mlflow-experiment", default="medical-segmentation")
    parser.add_argument("--run-name", default=None)
    parser.add_argument(
        "--allow-candidate-split",
        action="store_true",
        help="allow a filename-prefix split that is not patient-level verified",
    )
    parser.add_argument(
        "--reuse-work-dir",
        action="store_true",
        help="allow writing into a non-empty work directory (unsafe for formal runs)",
    )
    args = parser.parse_args(argv)
    return Config(**vars(args))


def main(argv: list[str] | None = None) -> dict[str, Any]:
    config = parse_args(argv)
    set_seed(config.seed)
    if config.device.type == "cuda":
        os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
        torch.cuda.empty_cache()

    if config.work_dir.exists() and any(config.work_dir.iterdir()) and not (config.dry_run or config.reuse_work_dir):
        raise FileExistsError(
            f"work directory is not empty: {config.work_dir}; "
            "choose a new --work-dir or explicitly pass --reuse-work-dir"
        )
    splits = load_split_manifest(
        config.split_manifest,
        config.data_root / "images",
        config.data_root / "masks",
        allow_candidate_split=config.allow_candidate_split,
    )
    config.work_dir.mkdir(parents=True, exist_ok=True)
    mlflow_module = start_mlflow(config)
    (config.work_dir / "config.json").write_text(json.dumps(config.to_json(), indent=2, ensure_ascii=False) + "\n")
    if mlflow_module is not None:
        mlflow_module.log_artifact(str(config.work_dir / "config.json"), artifact_path="run")
    loaders = make_loaders(config, splits)
    model = build_model(config).to(config.device)
    print(f"device={config.device}, network={config.network}, parameters={sum(p.numel() for p in model.parameters()):,}")

    criterion = MultiClassDiceCE()
    optimizer = torch.optim.AdamW(model.parameters(), lr=config.lr, weight_decay=config.weight_decay)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(config.epochs, 1), eta_min=1e-8)
    scaler = make_grad_scaler(config.device, config.amp)
    best_path = config.work_dir / "best_validation_model.pth"
    best_val_loss = float("inf")
    best_epoch = None
    history: list[dict[str, Any]] = []

    for epoch in range(1, config.epochs + 1):
        train_loss, steps = train_one_epoch(loaders["train"], model, criterion, optimizer, scaler, config, epoch)
        val_metrics = evaluate(loaders["validation"], model, criterion, config, "validation")
        scheduler.step()
        record = {
            "epoch": epoch,
            "train_loss": train_loss,
            "validation_loss": val_metrics["loss"],
            "validation_foreground_dice": val_metrics["per_class_metrics"][1]["dice"],
            "steps": steps,
        }
        history.append(record)
        if mlflow_module is not None:
            mlflow_module.log_metrics({
                "train_loss": float(train_loss),
                "validation_loss": float(val_metrics["loss"]),
                "validation_foreground_dice": float(val_metrics["per_class_metrics"][1]["dice"]),
            }, step=epoch)
        if val_metrics["loss"] < best_val_loss:
            best_val_loss = val_metrics["loss"]
            best_epoch = epoch
            save_checkpoint(best_path, model, optimizer, scheduler, scaler, epoch, val_metrics, config)
            print(f"new best validation checkpoint: epoch={epoch}, loss={best_val_loss:.6f}")
        if config.dry_run:
            break

    if best_epoch is None or not best_path.exists():
        raise RuntimeError("no validation checkpoint was produced")
    checkpoint = torch.load(best_path, map_location=config.device, weights_only=True)
    model.load_state_dict(checkpoint["model_state_dict"])
    test_metrics = evaluate(loaders["test"], model, criterion, config, "test")
    (config.work_dir / "history.json").write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n")
    (config.work_dir / "test_metrics.json").write_text(json.dumps(test_metrics, indent=2, ensure_ascii=False, default=float) + "\n")
    summary = {
        "status": "passed",
        "dry_run": config.dry_run,
        "device": device_summary(config.device),
        "network": config.network,
        "mlflow_run_id": config.mlflow_run_id,
        "best_epoch": best_epoch,
        "selection_split": "validation",
        "selection_metric": "validation_loss",
        "best_validation_loss": best_val_loss,
        "test_evaluated_once_after_checkpoint_restore": True,
        "work_dir": str(config.work_dir.resolve()),
        "test_loss": test_metrics["loss"],
        "test_foreground_dice": test_metrics["per_class_metrics"][1]["dice"],
    }
    (config.work_dir / "run_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    if mlflow_module is not None:
        log_numeric_metrics(mlflow_module, test_metrics, "test", best_epoch or 0)
        mlflow_module.log_artifacts(str(config.work_dir), artifact_path="run")
        mlflow_module.set_tag("run_id_summary", config.mlflow_run_id or "none")
        mlflow_module.end_run()
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    main()
