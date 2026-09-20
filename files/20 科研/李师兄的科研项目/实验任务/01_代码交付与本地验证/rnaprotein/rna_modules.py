# -*- coding: utf-8 -*-
import torch
import torch.nn as nn
import torch.nn.functional as F

from constants import NUM_NT_TYPES, NUM_RNA_POINTS, RNAPoint, NUM_TORSION
from layers import AngularEncoding
from geometry import (
    directions_from_frame, pairwise_distances, pairwise_frame_angles,
    pairwise_directions_from_frame, pair_normal_features, vector_to_local
)
from geo_attention import GAEncoder


class PerNucleotideEncoder(nn.Module):
    """Rich RNA encoder: backbone torsions + phosphate oxygens + sugar + full-base geometry."""
    def __init__(self,feat_dim,args):
        super().__init__()
        self.args=args
        self.nt_embed=nn.Embedding(NUM_NT_TYPES,feat_dim)
        self.dihed_embed=AngularEncoding()
        self.sugar_dim=max(4,feat_dim//4)
        self.sugar_embed=nn.Embedding(2,self.sugar_dim)
        # 7 torsions ->91D; 7 C4'->rich points ->21D; base-plane normal ->3D.
        in_dim=feat_dim + self.dihed_embed.get_out_dim(NUM_TORSION) + 21 + 3 + self.sugar_dim
        self.out_mlp=nn.Sequential(
            nn.Linear(in_dim,feat_dim),nn.ReLU(),
            nn.Linear(feat_dim,feat_dim)
        )

    def forward(self,batch,pretrain=False):
        nt=batch["nt"]
        mask_res=batch["frame_mask"][:,:,0].bool()
        f_nt=self.nt_embed(nt)
        f_tor=self.dihed_embed(batch["torsion"]) * batch["torsion_mask"].repeat_interleave(13,dim=-1).float()
        f_dir=directions_from_frame(
            batch["frame_pos"],batch["pos_atoms"],batch["mask_atoms"],
            [int(RNAPoint.P),int(RNAPoint.OP1),int(RNAPoint.OP2),int(RNAPoint.C1),
             int(RNAPoint.N),int(RNAPoint.BASE_CENTER),int(RNAPoint.BASE_EDGE)]
        )
        bn=vector_to_local(batch["frame_pos"],batch["base_normal"])
        bn=bn*batch["base_normal_mask"].unsqueeze(-1).float()
        is_dna=batch.get("is_dna",torch.zeros_like(nt)).long().clamp(0,1)
        f_sugar=self.sugar_embed(is_dna)
        out=self.out_mlp(torch.cat([f_nt,f_tor,f_dir,bn,f_sugar],dim=-1))
        return out*mask_res.unsqueeze(-1).float()


class NucleotidePairEncoder(nn.Module):
    def __init__(self,feat_dim,max_relpos=32):
        super().__init__()
        self.max_relpos=max_relpos
        self.nt_pair_embed=nn.Embedding(NUM_NT_TYPES*NUM_NT_TYPES,feat_dim)
        self.relpos_embed=nn.Embedding(2*max_relpos+1,feat_dim)
        self.ntpair_to_distcoef=nn.Embedding(NUM_NT_TYPES*NUM_NT_TYPES,NUM_RNA_POINTS*NUM_RNA_POINTS)
        nn.init.zeros_(self.ntpair_to_distcoef.weight)
        self.distance_embed=nn.Sequential(
            nn.Linear(NUM_RNA_POINTS*NUM_RNA_POINTS,feat_dim),nn.ReLU(),
            nn.Linear(feat_dim,feat_dim),nn.ReLU()
        )
        self.dihedral_embed=AngularEncoding()
        # +3 base-plane relative orientation values.
        in_dim=feat_dim*3 + self.dihedral_embed.get_out_dim(3) + 12 + 3
        self.out_mlp=nn.Sequential(nn.Linear(in_dim,feat_dim),nn.ReLU(),nn.Linear(feat_dim,feat_dim))

    def forward(self,batch,nt=None):
        x=batch["nt"] if nt is None else nt
        mask_res=batch["frame_mask"][:,:,0].bool()
        mask_pair=mask_res[:,:,None] & mask_res[:,None,:]
        pair_idx=x[:,:,None]*NUM_NT_TYPES + x[:,None,:]
        f_id=self.nt_pair_embed(pair_idx)
        same=batch["chain_nb"][:,:,None] == batch["chain_nb"][:,None,:]
        rel=torch.clamp(batch["res_nb"][:,:,None]-batch["res_nb"][:,None,:],-self.max_relpos,self.max_relpos)
        f_rel=self.relpos_embed(rel+self.max_relpos)*same.unsqueeze(-1).float()
        d,dm=pairwise_distances(batch["pos_atoms"],batch["mask_atoms"])
        d=d/10.0
        c=F.softplus(self.ntpair_to_distcoef(pair_idx))
        f_dist=self.distance_embed(torch.exp(-c*d*d)*dm.float())
        f_ang=self.dihedral_embed(pairwise_frame_angles(batch["frame_pos"]))
        f_dir=pairwise_directions_from_frame(batch["frame_pos"],batch["frame_mask"])
        f_plane=pair_normal_features(batch["base_normal"],batch["base_normal_mask"],batch["frame_pos"][:,:,0])
        out=self.out_mlp(torch.cat([f_id,f_rel,f_dist,f_ang,f_dir,f_plane],dim=-1))
        if "pretrain_mask" in batch:
            hidden = batch["pretrain_mask"]
            mask_pair = mask_pair & ~(hidden[:, :, None] | hidden[:, None, :])
        return out*mask_pair.unsqueeze(-1).float()


class RNAGAEncoder(GAEncoder):
    def __init__(self,node_feat_dim,pair_feat_dim,num_layers,args,codebook_head=1):
        super().__init__(node_feat_dim,pair_feat_dim,num_layers,args,0,1,2,codebook_head)
