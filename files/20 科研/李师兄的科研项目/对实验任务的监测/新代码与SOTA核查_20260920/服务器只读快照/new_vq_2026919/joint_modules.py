# -*- coding: utf-8 -*-
import torch
import torch.nn as nn
import torch.nn.functional as F

from layers import AngularEncoding
from geometry import (
    pairwise_distances, pairwise_frame_angles,
    pairwise_directions_from_frame, pair_normal_features
)
from geo_attention import GAEncoder


class JointPairEncoder(nn.Module):
    """
    Pair features for the unified protein-RNA interface graph.
    Uses PP/RR/PR/RP type, sequence relation, all 8x8 rich-point distances,
    local-frame orientation, and aromatic/base plane orientation.
    """
    def __init__(self,feat_dim,num_points=8,max_relpos=32):
        super().__init__()
        self.max_relpos=max_relpos
        self.pair_type_embed=nn.Embedding(4,feat_dim)   # PP, RR, PR, RP
        self.relpos_embed=nn.Embedding(2*max_relpos+1,feat_dim)
        self.type_to_distcoef=nn.Embedding(4,num_points*num_points)
        nn.init.zeros_(self.type_to_distcoef.weight)
        self.distance_embed=nn.Sequential(
            nn.Linear(num_points*num_points,feat_dim),nn.ReLU(),
            nn.Linear(feat_dim,feat_dim),nn.ReLU()
        )
        self.dihedral_embed=AngularEncoding()
        in_dim=feat_dim*3 + self.dihedral_embed.get_out_dim(3) + 12 + 3
        self.out_mlp=nn.Sequential(
            nn.Linear(in_dim,feat_dim),nn.ReLU(),
            nn.Linear(feat_dim,feat_dim)
        )

    def forward(self,b):
        mod=b["modality"] # 0 protein, 1 RNA
        pair_type=mod[:,:,None]*2 + mod[:,None,:]  # 0 PP,1 PR,2 RP,3 RR
        f_type=self.pair_type_embed(pair_type)

        same_chain=b["chain_nb"][:,:,None] == b["chain_nb"][:,None,:]
        same_mod=mod[:,:,None] == mod[:,None,:]
        rel=torch.clamp(b["res_nb"][:,:,None]-b["res_nb"][:,None,:],-self.max_relpos,self.max_relpos)
        f_rel=self.relpos_embed(rel+self.max_relpos)*(same_chain & same_mod).unsqueeze(-1).float()

        d,dm=pairwise_distances(b["pos_atoms"],b["mask_atoms"])
        d=d/10.0
        c=F.softplus(self.type_to_distcoef(pair_type))
        f_dist=self.distance_embed(torch.exp(-c*d*d)*dm.float())

        f_ang=self.dihedral_embed(pairwise_frame_angles(b["frame_pos"]))
        f_dir=pairwise_directions_from_frame(b["frame_pos"],b["frame_mask"])
        f_plane=pair_normal_features(b["plane_normal"],b["plane_normal_mask"],b["frame_pos"][:,:,0])
        out=self.out_mlp(torch.cat([f_type,f_rel,f_dist,f_ang,f_dir,f_plane],dim=-1))
        valid=b["frame_mask"][:,:,0]
        mask_pair = valid[:, :, None] & valid[:, None, :]
        if "pretrain_mask" in b:
            hidden = b["pretrain_mask"]
            mask_pair = mask_pair & ~(hidden[:, :, None] | hidden[:, None, :])
        return out*mask_pair.unsqueeze(-1).float()


class JointGAEncoder(GAEncoder):
    def __init__(self,node_feat_dim,pair_feat_dim,num_layers,args):
        super().__init__(node_feat_dim,pair_feat_dim,num_layers,args,0,1,2,1)
