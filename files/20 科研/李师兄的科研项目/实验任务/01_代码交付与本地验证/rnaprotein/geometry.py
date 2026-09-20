# -*- coding: utf-8 -*-
import torch


def angstrom_to_nm(x):
    return x / 10.0


def safe_normalize(v, eps=1e-8):
    return v / v.norm(dim=-1, keepdim=True).clamp(min=eps)


def construct_3d_basis(center, p1, p2):
    """Returns R (...,3,3), basis vectors as columns."""
    e1 = safe_normalize(p1 - center)
    v2 = p2 - center
    v2 = v2 - (v2 * e1).sum(dim=-1, keepdim=True) * e1
    e2 = safe_normalize(v2)
    e3 = safe_normalize(torch.cross(e1, e2, dim=-1))

    bad = e3.norm(dim=-1, keepdim=True) < 0.5
    if bad.any():
        z = torch.zeros_like(e1); z[..., 2] = 1.0
        alt = torch.cross(e1, z, dim=-1)
        alt_bad = alt.norm(dim=-1, keepdim=True) < 1e-4
        x = torch.zeros_like(e1); x[..., 0] = 1.0
        alt = torch.where(alt_bad, torch.cross(e1, x, dim=-1), alt)
        e3 = torch.where(bad, safe_normalize(alt), e3)
        e2 = safe_normalize(torch.cross(e3, e1, dim=-1))
    return torch.stack([e1, e2, e3], dim=-1)


def _expand_R(R, x):
    out = R
    for _ in range(max(0, x.dim() - 3)):
        out = out.unsqueeze(-3)
    return out


def local_to_global(R, t, x):
    Re = _expand_R(R, x)
    te = t
    for _ in range(max(0, x.dim() - 3)):
        te = te.unsqueeze(-2)
    return torch.matmul(Re, x.unsqueeze(-1)).squeeze(-1) + te


def global_to_local(R, t, x):
    Re = _expand_R(R, x)
    te = t
    for _ in range(max(0, x.dim() - 3)):
        te = te.unsqueeze(-2)
    y = x - te
    return torch.matmul(Re.transpose(-1, -2), y.unsqueeze(-1)).squeeze(-1)


def frame_basis(frame_pos):
    return construct_3d_basis(frame_pos[:, :, 0], frame_pos[:, :, 1], frame_pos[:, :, 2])


def directions_from_frame(frame_pos, target_pos, target_mask, target_indices):
    """Anchor->selected rich points, represented in each node's local frame."""
    R = frame_basis(frame_pos)
    anchor = frame_pos[:, :, 0]
    feats = []
    for idx in target_indices:
        v = safe_normalize(target_pos[:, :, idx] - anchor)
        v_local = torch.matmul(R.transpose(-1, -2), v.unsqueeze(-1)).squeeze(-1)
        feats.append(v_local * target_mask[:, :, idx].unsqueeze(-1).float())
    return torch.cat(feats, dim=-1)


def vector_to_local(frame_pos, v):
    R = frame_basis(frame_pos)
    return torch.matmul(R.transpose(-1, -2), v.unsqueeze(-1)).squeeze(-1)


def pairwise_frame_angles(frame_pos):
    R = frame_basis(frame_pos)
    rel = torch.matmul(R.transpose(-1, -2).unsqueeze(2), R.unsqueeze(1))
    a = torch.atan2(rel[..., 2, 1], rel[..., 2, 2])
    b = torch.atan2(-rel[..., 2, 0], torch.sqrt(rel[..., 2, 1]**2 + rel[..., 2, 2]**2 + 1e-8))
    c = torch.atan2(rel[..., 1, 0], rel[..., 0, 0])
    return torch.stack([a, b, c], dim=-1)


def pairwise_directions_from_frame(frame_pos, frame_mask):
    """12D rigid-motion-invariant pair direction descriptor."""
    R = frame_basis(frame_pos)
    t = frame_pos[:, :, 0]
    ti = t[:, :, None, :]
    tj = t[:, None, :, :]
    Ri = R[:, :, None, :, :]
    Rj = R[:, None, :, :, :]

    def to_local(Rx, v):
        return torch.matmul(Rx.transpose(-1, -2), v.unsqueeze(-1)).squeeze(-1)

    v1 = to_local(Ri, safe_normalize(tj - ti))
    v2 = to_local(Rj, safe_normalize(ti - tj))
    p1j = frame_pos[:, None, :, 1, :]
    p2j = frame_pos[:, None, :, 2, :]
    v3 = to_local(Ri, safe_normalize(p1j - ti))
    v4 = to_local(Ri, safe_normalize(p2j - ti))
    valid = (frame_mask[:, :, 0][:, :, None] & frame_mask[:, :, 0][:, None, :]).unsqueeze(-1).float()
    return torch.cat([v1, v2, v3, v4], dim=-1) * valid


def pairwise_distances(pos, mask):
    d = torch.linalg.norm(
        pos[:, :, None, :, None, :] - pos[:, None, :, None, :, :], dim=-1
    )
    m = mask[:, :, None, :, None] & mask[:, None, :, None, :]
    B, L, _, A, _ = d.shape
    return d.reshape(B, L, L, A*A), m.reshape(B, L, L, A*A)


def pair_normal_features(normal, normal_mask, anchor_pos):
    """
    Three orientation scalars:
      |n_i dot n_j|, |n_i dot r_ij|, |n_j dot r_ij|.
    They are nonzero only where the corresponding normals exist.
    """
    ni = normal[:, :, None, :]
    nj = normal[:, None, :, :]
    rij = safe_normalize(anchor_pos[:, None, :, :] - anchor_pos[:, :, None, :])
    both = (normal_mask[:, :, None] & normal_mask[:, None, :]).float()
    mi = normal_mask[:, :, None].float()
    mj = normal_mask[:, None, :].float()
    f0 = (ni * nj).sum(-1).abs() * both
    f1 = (ni * rij).sum(-1).abs() * mi
    f2 = (nj * rij).sum(-1).abs() * mj
    return torch.stack([f0, f1, f2], dim=-1)
