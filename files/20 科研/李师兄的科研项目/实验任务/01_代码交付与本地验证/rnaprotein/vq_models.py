"""Reusable VQ wrappers for the three-stage pretraining design.
Protein: Protein GA -> Protein VQ
RNA: RNA GA -> RNA VQ
Complex: Complex GA -> Complex VQ
"""
import torch.nn as nn
from vq import VectorQuantizer

class ProteinCodebook(nn.Module):
    def __init__(self, dim=128, size=256):
        super().__init__(); self.vq=VectorQuantizer(dim,codebook_size=size)
    def forward(self,x): return self.vq(x)

class RNACodebook(nn.Module):
    def __init__(self, dim=128, size=256):
        super().__init__(); self.vq=VectorQuantizer(dim,codebook_size=size)
    def forward(self,x): return self.vq(x)

class ComplexCodebook(nn.Module):
    def __init__(self, dim=128, size=256):
        super().__init__(); self.vq=VectorQuantizer(dim,codebook_size=size)
    def forward(self,x): return self.vq(x)
