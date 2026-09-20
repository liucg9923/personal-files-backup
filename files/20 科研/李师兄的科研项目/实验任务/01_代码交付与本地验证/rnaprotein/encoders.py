# -*- coding: utf-8 -*-
import torch
import torch.nn as nn

from protein_modules import PerResidueEncoder, ResiduePairEncoder, ProteinGAEncoder
from rna_modules import PerNucleotideEncoder, NucleotidePairEncoder, RNAGAEncoder


class MeanMaxPool(nn.Module):
    def forward(self,h,mask):
        mask=mask.bool()
        hz=h*mask.unsqueeze(-1).float()
        mean=hz.sum(1)/mask.float().sum(1,keepdim=True).clamp(min=1)
        mx=h.masked_fill(~mask.unsqueeze(-1),float("-inf")).max(1).values
        return torch.cat([mean,mx],dim=-1)


class ProteinNodeEncoder(nn.Module):
    """Protein-specific stem + branch GA; returns per-residue embeddings (no pooling)."""
    def __init__(self,args):
        super().__init__()
        F=args.node_feat_dim
        self.single=PerResidueEncoder(F,args)
        self.pair=ResiduePairEncoder(args.pair_feat_dim)
        self.ga=ProteinGAEncoder(F,args.pair_feat_dim,args.branch_layers,args)
    def forward(self,b):
        h=self.single(b); z=self.pair(b)
        return self.ga(b,h,z)


class RNANodeEncoder(nn.Module):
    """RNA-specific stem + branch GA; returns per-nucleotide embeddings (no pooling)."""
    def __init__(self,args):
        super().__init__()
        F=args.node_feat_dim
        self.single=PerNucleotideEncoder(F,args)
        self.pair=NucleotidePairEncoder(args.pair_feat_dim)
        self.ga=RNAGAEncoder(F,args.pair_feat_dim,args.branch_layers,args)
    def forward(self,b):
        h=self.single(b); z=self.pair(b)
        return self.ga(b,h,z)
