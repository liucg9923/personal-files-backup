"""Versioned checkpoints preserve the frozen query feature space and learned codes."""
from pathlib import Path
import torch

FORMAT = "rnaprotein-codebooks-v1"
STAGES = ("protein", "rna", "complex")


def backbone_state(model):
    return {k: v.detach().cpu().clone() for k, v in model.state_dict().items() if not k.startswith("head.")}


def read_checkpoint(path):
    checkpoint = torch.load(Path(path), map_location="cpu", weights_only=True)
    if checkpoint.get("format") != FORMAT:
        raise ValueError("Not a rnaprotein codebook checkpoint")
    return checkpoint


def apply_backbone(model, checkpoint):
    if checkpoint["model_args"] != model.model_args:
        raise ValueError(f"Model configuration mismatch: checkpoint={checkpoint['model_args']}, model={model.model_args}")
    state = checkpoint["backbone_state"]
    expected = backbone_state(model)
    if set(state) != set(expected):
        raise ValueError("Checkpoint backbone keys do not match; refusing a partial load")
    for k, v in state.items():
        if v.shape != expected[k].shape or not torch.isfinite(v).all():
            raise ValueError(f"Invalid checkpoint tensor: {k}")
    missing, unexpected = model.load_state_dict(state, strict=False)
    if unexpected or any(not k.startswith("head.") for k in missing):
        raise ValueError(f"Invalid load: missing={missing}, unexpected={unexpected}")


def load_for_finetuning(model, path):
    checkpoint = read_checkpoint(path)
    if set(checkpoint["completed_stages"]) != set(STAGES):
        raise ValueError(
            "Fine-tuning requires a completed joint-pretraining checkpoint "
            "with all three trained VQ codebooks"
        )
    apply_backbone(model, checkpoint)
    model.requires_grad_(True)
    for stage in STAGES:
        getattr(model, stage + "_vq").requires_grad_(False)
    return checkpoint["protocol"]
