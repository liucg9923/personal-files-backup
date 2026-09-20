"""Masked VQ with explicit gradient routing for frozen-encoder pretraining."""
import torch
from torch import nn
from torch.nn import functional as F


class VectorQuantizer(nn.Module):
    def __init__(self, dim, codebook_size=256, commitment=0.25, normalize=False):
        super().__init__()
        if dim < 1 or codebook_size < 1:
            raise ValueError("VQ dimensions must be positive")
        self.codebook = nn.Parameter(torch.randn(codebook_size, dim))
        self.commitment = commitment
        self.normalize = normalize

    def vectors(self, x):
        return F.normalize(x.float(), dim=-1) if self.normalize else x.float()

    def forward(self, z, mask=None, *, straight_through=True):
        """Direct q trains codebook; straight-through q trains the encoder.

        Padding returns zero vectors and index -1, and never contributes to loss.
        No usage statistics or resets happen implicitly in this method.
        """
        if z.shape[-1] != self.codebook.shape[-1]:
            raise ValueError("VQ feature dimension mismatch")
        if mask is None:
            mask = torch.ones(z.shape[:-1], dtype=torch.bool, device=z.device)
        if mask.shape != z.shape[:-1]:
            raise ValueError("VQ mask shape mismatch")
        mask = mask.bool()
        x = self.vectors(z[mask])
        c = self.vectors(self.codebook)
        indices = torch.full(mask.shape, -1, dtype=torch.long, device=z.device)
        out = torch.zeros_like(z)
        if x.shape[0] == 0:
            return out, indices, z.sum() * 0 + self.codebook.sum() * 0
        dist = x.square().sum(-1, keepdim=True) - 2 * x @ c.T + c.square().sum(-1)
        idx = dist.argmin(-1)
        q = c[idx]
        loss = F.mse_loss(q, x.detach()) + self.commitment * F.mse_loss(x, q.detach())
        values = x + (q - x).detach() if straight_through else q
        out[mask] = values.to(z.dtype)
        indices[mask] = idx
        return out, indices, loss

    @torch.no_grad()
    def initialize(self, features, iterations=10):
        """Sample initialization followed by a few (spherical) k-means steps."""
        x = self.vectors(features.reshape(-1, features.shape[-1]))
        if len(x) == 0 or not torch.isfinite(x).all():
            raise ValueError("Codebook initialization needs finite valid features")
        k = len(self.codebook)
        ids = torch.randperm(len(x), device=x.device)
        ids = ids.repeat((k + len(x) - 1) // len(x))[:k]
        centers = x[ids].clone()
        for _ in range(iterations):
            d = x.square().sum(-1, keepdim=True) - 2 * x @ centers.T + centers.square().sum(-1)
            assignment = d.argmin(-1)
            counts = torch.bincount(assignment, minlength=k)
            sums = torch.zeros_like(centers).index_add_(0, assignment, x)
            means = sums / counts.clamp_min(1).unsqueeze(-1)
            centers = torch.where((counts > 0).unsqueeze(-1), self.vectors(means), centers)
        self.codebook.copy_(centers)

    @torch.no_grad()
    def reset_dead(self, dead, features, optimizer=None):
        """Re-seed long-unused rows from valid encoder outputs; clear Adam state."""
        n = int(dead.sum())
        if not n:
            return 0
        x = self.vectors(features)
        if not len(x):
            return 0
        idx = torch.randperm(len(x), device=x.device).repeat((n + len(x) - 1) // len(x))[:n]
        self.codebook[dead] = x[idx]
        if optimizer is not None:
            for value in optimizer.state.get(self.codebook, {}).values():
                if torch.is_tensor(value) and value.shape == self.codebook.shape:
                    value[dead] = 0
        return n


def usage_statistics(counts):
    counts = counts.detach().float()
    total = counts.sum()
    if total == 0:
        return {"active_codes": 0, "usage_fraction": 0.0, "perplexity": 0.0, "tokens": 0}
    p = counts[counts > 0] / total
    return {"active_codes": int((counts > 0).sum()),
            "usage_fraction": float((counts > 0).float().mean()),
            "perplexity": float(torch.exp(-(p * p.log()).sum())), "tokens": int(total)}
