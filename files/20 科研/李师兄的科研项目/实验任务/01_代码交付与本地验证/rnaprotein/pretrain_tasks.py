"""Label-free denoising tasks for the existing three VQ insertion points."""
from pathlib import Path
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import Dataset
from constants import AA_UNK, NUM_AA_TYPES, NUM_NT_TYPES
from dataset import collate


class StructureDataset(Dataset):
    """Read PDB identifiers only: affinity labels and fold columns are not used."""
    def __init__(self, csv, root, max_samples=None):
        self.ids = pd.read_csv(csv, usecols=["PDB"])["PDB"].astype(str).str.strip().tolist()
        if not self.ids or len(set(self.ids)) != len(self.ids):
            raise ValueError("Pretraining requires nonempty unique PDB identifiers")
        if max_samples is not None:
            if max_samples < 1:
                raise ValueError("max_samples must be positive")
            self.ids = self.ids[:max_samples]
        self.root = Path(root)
        self.cache = {}
        missing = [pid for pid in self.ids if not (self.root / f"{pid}.pt").is_file()]
        if missing:
            raise FileNotFoundError(f"Missing {len(missing)} structures: {missing[:5]}")

    def __len__(self):
        return len(self.ids)

    def __getitem__(self, i):
        pid = self.ids[i]
        if pid not in self.cache:
            data = torch.load(self.root / f"{pid}.pt", map_location="cpu", weights_only=True)
            if data.get("meta", {}).get("feature_schema") != "rich8_branch_then_joint_v1":
                raise ValueError(f"Wrong feature schema: {pid}")
            for name in ("protein", "rna"):
                b = data[name]
                if not b["frame_mask"][:, 0].all():
                    raise ValueError(f"{pid}: valid residues must precede padding")
            self.cache[pid] = data
        b = self.cache[pid]
        return b["protein"], b["rna"], 0.0, pid, b["meta"]


def choose_mask(valid, ratio):
    if not 0 < ratio <= 1:
        raise ValueError("mask_ratio must lie in (0, 1]")
    chosen = (torch.rand(valid.shape, device=valid.device) < ratio) & valid
    for i in range(len(valid)):
        ids = valid[i].nonzero().flatten()
        if len(ids) and not chosen[i].any():
            chosen[i, ids[torch.randint(len(ids), (), device=ids.device)]] = True
    return chosen


def corrupt_batch(batch, kind, ratio=0.15, noise_std=1.0, selected=None):
    """Return a clone; never mutate cached clean targets.

    Hide type, torsion values AND masks, rich geometry and type-dependent flags.
    Replace selected local frames by random orthonormal frames at noisy anchors.
    Pair encoders zero every pair touching a selected node; IPA uses only these
    corrupted frames/anchors. Unselected structural context remains available.
    """
    if noise_std <= 0:
        raise ValueError("Positive coordinate noise is required for distance denoising")
    valid = batch["frame_mask"][:, :, 0].bool()
    selected = choose_mask(valid, ratio) if selected is None else selected.bool() & valid
    b = {k: v.clone() for k, v in batch.items()}
    b["pretrain_mask"] = selected.clone()
    key = "aa" if kind == "protein" else "nt"
    b[key][selected] = AA_UNK if kind == "protein" else NUM_NT_TYPES - 1
    if kind == "protein":
        for k in ("phi", "psi", "omega", "chi", "sc_normal", "mut_flag"):
            b[k][selected] = 0
        for k in ("phi_mask", "psi_mask", "omega_mask", "chi_mask", "sc_normal_mask"):
            b[k][selected] = False
    else:
        for k in ("torsion", "base_normal", "is_dna"):
            b[k][selected] = 0
        for k in ("torsion_mask", "base_normal_mask"):
            b[k][selected] = False
        # pair_map is not currently encoded, but do not preserve selected partners.
        if "pair_map" in b:
            b["pair_map"].fill_(-1)
    n = int(selected.sum())
    if n:
        anchors = batch["frame_pos"][:, :, 0][selected]
        anchors = anchors + torch.randn_like(anchors) * noise_std
        rotation, _ = torch.linalg.qr(torch.randn(n, 3, 3, device=anchors.device, dtype=anchors.dtype))
        rotation[:, :, 2] *= torch.linalg.det(rotation).unsqueeze(-1)
        frames = torch.stack([anchors, anchors + rotation[:, :, 0], anchors + rotation[:, :, 1]], 1)
        b["frame_pos"][selected] = frames
        b["frame_mask"][selected] = True
        b["pos_atoms"][selected] = anchors[:, None, :].expand(-1, 8, -1)
        atom_masks = torch.zeros(n, 8, dtype=torch.bool, device=anchors.device)
        atom_masks[:, 1 if kind == "protein" else 3] = True
        b["mask_atoms"][selected] = atom_masks
    return b, selected


def torsion_targets(b, kind):
    if kind == "rna":
        return b["torsion"], b["torsion_mask"]
    angles = torch.cat([b[k].unsqueeze(-1) for k in ("phi", "psi", "omega")] + [b["chi"]], -1)
    masks = torch.cat([b[k + "_mask"].unsqueeze(-1) for k in ("phi", "psi", "omega")] + [b["chi_mask"]], -1)
    return angles, masks


class ReconstructionHeads(nn.Module):
    def __init__(self, dim, distance_bins=32):
        super().__init__()
        self.protein_angles = nn.Sequential(nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, 14))
        self.rna_angles = nn.Sequential(nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, 14))
        self.protein_types = nn.Sequential(nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, NUM_AA_TYPES))
        self.rna_types = nn.Sequential(nn.Linear(dim, dim), nn.ReLU(), nn.Linear(dim, NUM_NT_TYPES))
        self.distance = nn.Sequential(nn.Linear(2 * dim, dim), nn.ReLU(), nn.Linear(dim, distance_bins))
        self.register_buffer("distance_edges", torch.linspace(2.0, 22.0, distance_bins - 1))


def set_stage(model, heads, stage):
    model.eval()
    model.requires_grad_(False)
    heads.requires_grad_(False)
    getattr(model, stage + "_vq").requires_grad_(True)
    if stage == "complex":
        heads.distance.requires_grad_(True)
    else:
        getattr(heads, stage + "_angles").requires_grad_(True)
        getattr(heads, stage + "_types").requires_grad_(True)
    heads.train()
    return [p for module in (model, heads) for p in module.parameters() if p.requires_grad]


@torch.no_grad()
def encode_corrupted(model, stage, pb, rb, mask_ratio, noise_std):
    if stage == "protein":
        cp, selected = corrupt_batch(pb, "protein", mask_ratio, noise_std)
        return model.protein_encoder(cp), cp["frame_mask"][:, :, 0], selected
    if stage == "rna":
        cr, selected = corrupt_batch(rb, "rna", mask_ratio, noise_std)
        return model.rna_encoder(cr), cr["frame_mask"][:, :, 0], selected
    cp, sp = corrupt_batch(pb, "protein", mask_ratio, noise_std)
    cr, sr = corrupt_batch(rb, "rna", mask_ratio, noise_std)
    hp, hr = model.protein_encoder(cp), model.rna_encoder(cr)
    qp = model.protein_vq(hp, cp["frame_mask"][:, :, 0])[0]
    qr = model.rna_vq(hr, cr["frame_mask"][:, :, 0])[0]
    h, joint = model._pack_joint(hp + qp, hr + qr, cp, cr)
    h = model.joint_ga(joint, h, model.joint_pair(joint))
    return h, joint["frame_mask"][:, :, 0], (sp, sr)


def branch_loss(heads, stage, q, clean, selected):
    pred = getattr(heads, stage + "_angles")(q).reshape(*q.shape[:2], 7, 2)
    angles, valid_angles = torsion_targets(clean, stage)
    target = torch.stack((angles.sin(), angles.cos()), -1)
    mask = selected.unsqueeze(-1) & valid_angles
    angle_loss = F.mse_loss(pred[mask], target[mask]) if mask.any() else pred.sum() * 0
    type_key = "aa" if stage == "protein" else "nt"
    types = clean[type_key]
    type_mask = selected & (types >= 0) & (types < (20 if stage == "protein" else 5))
    logits = getattr(heads, stage + "_types")(q)
    type_loss = F.cross_entropy(logits[type_mask], types[type_mask]) if type_mask.any() else logits.sum() * 0
    return angle_loss + type_loss, {"angle_loss": float(angle_loss.detach()),
                                   "type_loss": float(type_loss.detach()),
                                   "angle_targets": int(mask.sum()), "type_targets": int(type_mask.sum())}


def complex_loss(heads, q, pb, rb, selected, max_pairs=2048):
    sp, sr = selected
    features, distances = [], []
    for b in range(len(q)):
        np_ = int(pb["frame_mask"][b, :, 0].sum())
        nr = int(rb["frame_mask"][b, :, 0].sum())
        pairs = (sp[b, :np_, None] | sr[b, None, :nr]).nonzero()
        if max_pairs > 0 and len(pairs) > max_pairs:
            pairs = pairs[torch.randperm(len(pairs), device=q.device)[:max_pairs]]
        if not len(pairs):
            continue
        pi, ri = pairs[:, 0], pairs[:, 1]
        # Decoder sees only quantized node embeddings, never distances or pair features.
        features.append(torch.cat((q[b, pi], q[b, np_ + ri]), -1))
        distances.append((pb["frame_pos"][b, pi, 0] - rb["frame_pos"][b, ri, 0]).norm(dim=-1))
    if not features:
        raise ValueError("No masked cross-modality pairs in the batch")
    target = torch.bucketize(torch.cat(distances), heads.distance_edges)
    logits = heads.distance(torch.cat(features))
    loss = F.cross_entropy(logits, target)
    return loss, {"distance_loss": float(loss.detach()), "distance_targets": len(target),
                  "distance_accuracy": float((logits.argmax(-1) == target).float().mean())}


def pretrain_step(model, heads, stage, pb, rb, mask_ratio=0.15, noise_std=1.0,
                  vq_weight=0.1, max_pairs=2048):
    h, valid, selected = encode_corrupted(model, stage, pb, rb, mask_ratio, noise_std)
    vq = getattr(model, stage + "_vq")
    # h is fixed; direct q is essential. STE would cut reconstruction -> codebook gradients.
    q, ids, vq_loss = vq(h, valid, straight_through=False)
    if stage == "complex":
        reconstruction, stats = complex_loss(heads, q, pb, rb, selected, max_pairs)
    else:
        reconstruction, stats = branch_loss(heads, stage, q, pb if stage == "protein" else rb, selected)
    loss = reconstruction + vq_weight * vq_loss
    stats.update(loss=float(loss.detach()), reconstruction_loss=float(reconstruction.detach()),
                 vq_loss=float(vq_loss.detach()),
                 quantization_mse=float(F.mse_loss(q[valid].detach(), vq.vectors(h[valid]))))
    return loss, stats, ids, h[valid].detach()
