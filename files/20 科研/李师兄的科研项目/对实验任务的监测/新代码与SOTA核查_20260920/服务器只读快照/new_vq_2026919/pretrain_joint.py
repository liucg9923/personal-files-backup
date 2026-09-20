#!/usr/bin/env python3
"""Single-stage joint pretraining of encoders, codebooks and reconstruction heads."""
import argparse
import hashlib
import json
import random
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from config import PRA310_CSV, PROCESSED_DIR, RUNS_DIR
from dataset import collate, move
from model import PRAHierarchicalJointRegressor
from pretrain_tasks import (
    StructureDataset,
    ReconstructionHeads,
    corrupt_batch,
    branch_loss,
    complex_loss,
)
from pretrain_io import FORMAT, STAGES, backbone_state
from vq import usage_statistics


def configure_training(model, heads):
    # All structural encoders and codebooks are trainable.
    model.requires_grad_(True).train()

    # The downstream affinity head is not used during pretraining.
    model.head.requires_grad_(False).eval()

    heads.requires_grad_(True).train()
    model.zero_grad(set_to_none=True)
    heads.zero_grad(set_to_none=True)


def branch_forward(model, pb, rb, mask_ratio, noise_std):
    cp, sp = corrupt_batch(pb, "protein", mask_ratio, noise_std)
    cr, sr = corrupt_batch(rb, "rna", mask_ratio, noise_std)

    # No no_grad here: reconstruction must train the encoders.
    hp = model.protein_encoder(cp)
    hr = model.rna_encoder(cr)
    return cp, cr, sp, sr, hp, hr


def joint_step(
    model, heads, pb, rb,
    mask_ratio=.15, noise_std=1., vq_weight=.1,
    protein_weight=1., rna_weight=1., distance_weight=1.,
    max_pairs=2048,
):
    # All tasks share the same corrupted inputs and branch features.
    cp, cr, sp, sr, hp, hr = branch_forward(
        model, pb, rb, mask_ratio, noise_std
    )
    mp = cp["frame_mask"][:, :, 0]
    mr = cr["frame_mask"][:, :, 0]

    # STE: reconstruction gradients reach the encoders.
    # VQ embedding losses update the codebooks.
    qp, ip, vp = model.protein_vq(hp, mp, straight_through=True)
    qr, ir, vr = model.rna_vq(hr, mr, straight_through=True)

    # Protein and RNA reconstruction losses.
    lp, ps = branch_loss(heads, "protein", qp, pb, sp)
    lr, rs = branch_loss(heads, "rna", qr, rb, sr)

    # Joint interface encoding.
    h, joint = model._pack_joint(hp + qp, hr + qr, cp, cr)
    h = model.joint_ga(joint, h, model.joint_pair(joint))

    mc = joint["frame_mask"][:, :, 0]
    qc, ic, vc = model.complex_vq(h, mc, straight_through=True)

    # Predict clean cross-modality distances from quantized features.
    ld, ds = complex_loss(
        heads, qc, pb, rb, (sp, sr), max_pairs
    )

    reconstruction = (
        protein_weight * lp
        + rna_weight * lr
        + distance_weight * ld
    )
    vq_loss = vp + vr + vc
    total = reconstruction + vq_weight * vq_loss

    stats = {
        "loss": float(total.detach()),
        "reconstruction_loss": float(reconstruction.detach()),
        "protein_loss": float(lp.detach()),
        "rna_loss": float(lr.detach()),
        "vq_loss": float(vq_loss.detach()),
        "protein_vq_loss": float(vp.detach()),
        "rna_vq_loss": float(vr.detach()),
        "complex_vq_loss": float(vc.detach()),
        **ds,
    }
    stats.update({"protein_" + k: v for k, v in ps.items()})
    stats.update({"rna_" + k: v for k, v in rs.items()})

    ids = {"protein": ip, "rna": ir, "complex": ic}
    features = {
        "protein": hp[mp].detach(),
        "rna": hr[mr].detach(),
        "complex": h[mc].detach(),
    }
    return total, stats, ids, features


def bounded_pool(previous, features, limit=8192):
    x = (
        features.detach()
        if previous is None
        else torch.cat((previous, features.detach()))
    )
    if len(x) > limit:
        x = x[torch.randperm(len(x), device=x.device)[:limit]]
    return x


@torch.no_grad()
def initialize_codebooks(model, loader, device, args):
    # Initialization only: no training stages or optimizer steps here.
    pools = {name: None for name in STAGES}

    for i, (pb, rb, _, _) in enumerate(loader):
        cp, cr, _, _, hp, hr = branch_forward(
            model, move(pb, device), move(rb, device),
            args.mask_ratio, args.noise_std,
        )
        pools["protein"] = bounded_pool(
            pools["protein"], hp[cp["frame_mask"][:, :, 0]]
        )
        pools["rna"] = bounded_pool(
            pools["rna"], hr[cr["frame_mask"][:, :, 0]]
        )
        if i + 1 >= args.init_batches:
            break

    model.protein_vq.initialize(pools["protein"])
    model.rna_vq.initialize(pools["rna"])

    # Initialize Complex codes using the initialized branch codebooks.
    for i, (pb, rb, _, _) in enumerate(loader):
        cp, cr, _, _, hp, hr = branch_forward(
            model, move(pb, device), move(rb, device),
            args.mask_ratio, args.noise_std,
        )
        qp = model.protein_vq(hp, cp["frame_mask"][:, :, 0])[0]
        qr = model.rna_vq(hr, cr["frame_mask"][:, :, 0])[0]

        h, joint = model._pack_joint(hp + qp, hr + qr, cp, cr)
        h = model.joint_ga(joint, h, model.joint_pair(joint))

        pools["complex"] = bounded_pool(
            pools["complex"], h[joint["frame_mask"][:, :, 0]]
        )
        if i + 1 >= args.init_batches:
            break

    model.complex_vq.initialize(pools["complex"])
    print(json.dumps({
        "event": "codebook_initialization",
        "tokens": {k: len(v) for k, v in pools.items()},
    }), flush=True)


def grad_norm(parameters):
    values = [
        p.grad.detach().float().square().sum()
        for p in parameters if p.grad is not None
    ]
    return float(torch.stack(values).sum().sqrt()) if values else 0.


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv", default=str(PRA310_CSV))
    p.add_argument("--processed-dir", default=str(PROCESSED_DIR))
    p.add_argument(
        "--out-dir", default=str(RUNS_DIR / "joint_single_pretrain")
    )
    p.add_argument(
        "--device",
        default="cuda:0" if torch.cuda.is_available() else "cpu",
    )

    integer_defaults = (
        ("epochs", 50), ("batch-size", 2),
        ("num-workers", 0), ("threads", 4), ("seed", 42),
        ("node-feat-dim", 128), ("pair-feat-dim", 64),
        ("joint-pair-feat-dim", 32),
        ("branch-layers", 2), ("joint-layers", 2),
        ("knn", 15), ("codebook-size", 256),
        ("distance-bins", 32), ("max-pairs", 2048),
        ("init-batches", 8), ("dead-patience", 3),
        ("checkpoint-interval", 10),
    )
    for name, default in integer_defaults:
        p.add_argument("--" + name, type=int, default=default)

    float_defaults = (
        ("encoder-lr", 1e-4), ("lr", 1e-3),
        ("cutoff", 15.), ("mask-ratio", .15),
        ("noise-std", 1.), ("vq-weight", .1),
        ("protein-weight", 1.), ("rna-weight", 1.),
        ("distance-weight", 1.),
    )
    for name, default in float_defaults:
        p.add_argument("--" + name, type=float, default=default)

    p.add_argument(
        "--vq-normalize",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    p.add_argument("--max-samples", type=int, help="Smoke tests only")
    p.add_argument("--max-batches", type=int, help="Smoke tests only")
    return p


def main(argv=None):
    ap = parser()
    a = ap.parse_args(argv)

    positive = (
        "epochs", "batch_size", "threads", "init_batches",
        "node_feat_dim", "pair_feat_dim", "joint_pair_feat_dim",
        "branch_layers", "joint_layers", "knn", "codebook_size",
        "encoder_lr", "lr", "cutoff", "noise_std", "vq_weight",
        "protein_weight", "rna_weight", "distance_weight",
    )
    if (
        any(getattr(a, k) <= 0 for k in positive)
        or not 0 < a.mask_ratio <= 1
    ):
        ap.error("Invalid positive parameter or mask-ratio")
    if (
        a.distance_bins < 2
        or min(a.num_workers, a.dead_patience, a.max_pairs) < 0
        or a.checkpoint_interval < 1
    ):
        ap.error("Invalid bins/workers/dead-patience/max-pairs")
    if a.max_batches is not None and a.max_batches < 1:
        ap.error("max-batches must be positive")

    random.seed(a.seed)
    np.random.seed(a.seed)
    torch.manual_seed(a.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(a.seed)
    torch.set_num_threads(a.threads)

    device = torch.device(a.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but unavailable")

    data = StructureDataset(a.csv, a.processed_dir, a.max_samples)
    if (
        Path(a.csv).name == "PRA310.csv"
        and a.max_samples is None
        and len(data) != 310
    ):
        raise ValueError("PRA310.csv should contain 310 unique structures")

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {out}")

    model = PRAHierarchicalJointRegressor(a).to(device)
    heads = ReconstructionHeads(
        a.node_feat_dim, a.distance_bins
    ).to(device)
    configure_training(model, heads)

    loader = DataLoader(
        data, batch_size=a.batch_size, shuffle=True,
        num_workers=a.num_workers, collate_fn=collate,
        pin_memory=device.type == "cuda",
    )

    protocol = {
        "pretraining_scheme": "single_stage_joint_v1",
        "uses_affinity_labels": False,
        "pretraining_csv": str(Path(a.csv).resolve()),
        "all_csv_structures_used": len(data),
        "encoder_updated_during_this_pretraining": True,
        "encoder_initialization": "random_then_trained",
        "structure_ids": data.ids,
        "smoke_test": (
            a.max_samples is not None or a.max_batches is not None
        ),
        "validation": "none; training metrics only",
        "evaluation_note": (
            "Pretraining on downstream evaluation structures "
            "is transductive."
        ),
    }

    manifest = {
        pid: hashlib.sha256(
            (Path(a.processed_dir) / f"{pid}.pt").read_bytes()
        ).hexdigest()
        for pid in data.ids
    }
    protocol["features_sha256"] = hashlib.sha256(
        json.dumps(manifest, sort_keys=True).encode()
    ).hexdigest()

    (out / "data_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    (out / "config.json").write_text(
        json.dumps({"args": vars(a), "protocol": protocol}, indent=2),
        encoding="utf-8",
    )

    print(json.dumps({
        "device": str(device),
        "structures": len(data),
        "epochs": a.epochs,
        "training": "one stage; all three tasks on every batch",
        "encoder_lr": a.encoder_lr,
        "codebook_head_lr": a.lr,
    }), flush=True)

    initialize_codebooks(model, loader, device, a)

    encoders = {
        n: p for n, p in model.named_parameters()
        if p.requires_grad and "_vq." not in n
    }
    codes = [
        p for n, p in model.named_parameters()
        if p.requires_grad and "_vq." in n
    ]
    trainable = (
        list(encoders.values()) + codes + list(heads.parameters())
    )

    optimizer = torch.optim.Adam([
        {"params": list(encoders.values()), "lr": a.encoder_lr},
        {"params": codes + list(heads.parameters()), "lr": a.lr},
    ])

    fixed_head = {
        k: v.detach().clone()
        for k, v in model.head.state_dict().items()
    }
    dead_epochs = {
        s: torch.zeros(a.codebook_size, dtype=torch.long, device=device)
        for s in STAGES
    }

    # One epoch loop. All tasks are optimized in every batch.
    for epoch in range(1, a.epochs + 1):
        before = {
            n: p.detach().clone() for n, p in encoders.items()
        }
        counts = {
            s: torch.zeros_like(dead_epochs[s]) for s in STAGES
        }
        pools = {s: None for s in STAGES}
        logs, seen = [], set()

        for batch_index, (pb, rb, _, meta) in enumerate(loader):
            optimizer.zero_grad(set_to_none=True)

            loss, stats, ids, features = joint_step(
                model, heads,
                move(pb, device), move(rb, device),
                a.mask_ratio, a.noise_std, a.vq_weight,
                a.protein_weight, a.rna_weight,
                a.distance_weight, a.max_pairs,
            )

            if not torch.isfinite(loss):
                raise FloatingPointError(
                    f"Nonfinite loss at epoch {epoch}"
                )

            loss.backward()

            stats["encoder_grad_norm"] = grad_norm(encoders.values())
            stats["codebook_grad_norm"] = grad_norm(codes)

            torch.nn.utils.clip_grad_norm_(
                trainable, 1., error_if_nonfinite=True
            )
            optimizer.step()

            for s in STAGES:
                counts[s] += torch.bincount(
                    ids[s][ids[s] >= 0],
                    minlength=a.codebook_size,
                )
                pools[s] = bounded_pool(pools[s], features[s])

            logs.append(stats)
            seen.update(meta["pdb"])
            if a.max_batches and batch_index + 1 >= a.max_batches:
                break

        updates = {}
        for name, param in encoders.items():
            module = name.split(".")[0]
            updates[module] = updates.get(module, 0) + int(
                not torch.equal(before[name], param.detach())
            )

        for required in ("protein_encoder", "rna_encoder", "joint_ga"):
            if not updates.get(required, 0):
                raise RuntimeError(
                    f"{required}: no weight update during epoch {epoch}"
                )

        resets = {}
        for s in STAGES:
            dead_epochs[s] = torch.where(
                counts[s] == 0,
                dead_epochs[s] + 1,
                torch.zeros_like(dead_epochs[s]),
            )
            resets[s] = 0
            if a.dead_patience and epoch < a.epochs:
                dead = dead_epochs[s] >= a.dead_patience
                resets[s] = getattr(model, s + "_vq").reset_dead(
                    dead, pools[s], optimizer
                )
                dead_epochs[s][dead] = 0

        row = {
            "stage": "joint",
            "split": "all_structures",
            "epoch": epoch,
            **{
                k: float(np.mean([r[k] for r in logs]))
                for k in logs[0]
            },
            "encoder_updated_tensors": updates,
            "codebooks": {
                s: {
                    **usage_statistics(counts[s]),
                    "dead_codes_reset": resets[s],
                }
                for s in STAGES
            },
            "structures_seen": len(seen),
            "batches": len(logs),
            "statistics_timing": (
                "assignments_during_epoch_before_any_reset"
            ),
        }

        print(json.dumps(row), flush=True)
        with (out / "history.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

        assert all(
            torch.equal(v, model.head.state_dict()[k])
            for k, v in fixed_head.items()
        )

        checkpoint = {
            "format": FORMAT,
            "model_args": model.model_args,
            "backbone_state": backbone_state(model),
            "heads_state": {
                k: v.detach().cpu()
                for k, v in heads.state_dict().items()
            },
            "stage": "joint",
            "epoch": epoch,
            "protocol": protocol,
            "pretrain_args": vars(a),
            "trained_codebooks": list(STAGES),
            "encoder_updated_tensors": updates,

            # Compatibility with the existing downstream loader.
            # These identify trained codebooks, not separate stages.
            "completed_stages": (
                list(STAGES) if epoch == a.epochs else []
            ),
        }
        # A resumable latest checkpoint is enough; writing it every epoch
        # adds substantial I/O to a 500-epoch run.
        if epoch % a.checkpoint_interval == 0 or epoch == a.epochs:
            torch.save(checkpoint, out / "joint_last.pt")

    torch.save(checkpoint, out / "pretrained_codebooks.pt")
    # Small, explicit export for inspecting or reusing just the three VQ
    # dictionaries.  The full pretrained checkpoint above remains the one
    # consumed by train.py because it also contains the encoders and Joint GA.
    torch.save({
        "format": FORMAT,
        "source_checkpoint": "pretrained_codebooks.pt",
        "model_args": model.model_args,
        "codebooks": {
            stage: getattr(model, stage + "_vq").codebook.detach().cpu().clone()
            for stage in STAGES
        },
    }, out / "vq_codebooks.pt")
    print(
        f"Finished single-stage pretraining: "
        f"{out / 'pretrained_codebooks.pt'}",
        flush=True,
    )


if __name__ == "__main__":
    main()
