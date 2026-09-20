# -*- coding: utf-8 -*-
import torch
import torch.nn as nn
import torch.nn.functional as F

from constants import NUM_AA_TYPES, NUM_PROT_POINTS, ProtPoint
from layers import AngularEncoding
from geometry import (
    directions_from_frame, pairwise_distances, pairwise_frame_angles,
    pairwise_directions_from_frame, pair_normal_features, vector_to_local
)
from geo_attention import GAEncoder


class PerResidueEncoder(nn.Module):
    """Rich protein residue encoder: backbone + chi1..4 + explicit side-chain geometry."""
    def __init__(self, feat_dim, args, max_aa_types=NUM_AA_TYPES):
        super().__init__()
        self.args=args
        self.aatype_embed=nn.Embedding(max_aa_types,feat_dim)
        self.dihed_embed=AngularEncoding()
        self.mut_embed=nn.Embedding(2,max(1,feat_dim//2),padding_idx=0)
        # 7 angles -> 91D, 7 CA->rich-point directions -> 21D,
        # aromatic side-chain plane normal -> 3D.
        in_dim=feat_dim + self.dihed_embed.get_out_dim(7) + 21 + 3 + max(1,feat_dim//2)
        self.out_mlp=nn.Sequential(
            nn.Linear(in_dim,feat_dim),nn.ReLU(),
            nn.Linear(feat_dim,feat_dim)
        )

    def forward(self,batch,pretrain=False):
        aa=batch["aa"]
        mask_res=batch["frame_mask"][:,:,0].bool()
        aa_feat=self.aatype_embed(aa)
        dih=torch.cat([
            batch["phi"][...,None],batch["psi"][...,None],batch["omega"][...,None],batch["chi"]
        ],dim=-1)
        dmask=torch.cat([
            batch["phi_mask"][...,None],batch["psi_mask"][...,None],batch["omega_mask"][...,None],batch["chi_mask"]
        ],dim=-1)
        dih_feat=self.dihed_embed(dih) * dmask.repeat_interleave(13,dim=-1).float()

        direct=directions_from_frame(
            batch["frame_pos"],batch["pos_atoms"],batch["mask_atoms"],
            [int(ProtPoint.N),int(ProtPoint.C),int(ProtPoint.O),int(ProtPoint.CB),
             int(ProtPoint.SC_CENTER),int(ProtPoint.SC_FUNC1),int(ProtPoint.SC_FUNC2)]
        )
        scn=vector_to_local(batch["frame_pos"],batch["sc_normal"])
        scn=scn*batch["sc_normal_mask"].unsqueeze(-1).float()
        mut=self.mut_embed(batch["mut_flag"].long())
        out=self.out_mlp(torch.cat([aa_feat,dih_feat,direct,scn,mut],dim=-1))
        return out*mask_res.unsqueeze(-1).float()


class ResiduePairEncoder(nn.Module):
    def __init__(self,feat_dim,max_num_atoms=NUM_PROT_POINTS,max_aa_types=NUM_AA_TYPES,max_relpos=32):
        super().__init__()
        self.max_num_atoms=max_num_atoms
        self.max_aa_types=max_aa_types
        self.max_relpos=max_relpos
        self.aa_pair_embed=nn.Embedding(max_aa_types*max_aa_types,feat_dim)
        self.relpos_embed=nn.Embedding(2*max_relpos+1,feat_dim)
        self.aapair_to_distcoef=nn.Embedding(max_aa_types*max_aa_types,max_num_atoms*max_num_atoms)
        nn.init.zeros_(self.aapair_to_distcoef.weight)
        self.distance_embed=nn.Sequential(
            nn.Linear(max_num_atoms*max_num_atoms,feat_dim),nn.ReLU(),
            nn.Linear(feat_dim,feat_dim),nn.ReLU()
        )
        self.dihedral_embed=AngularEncoding()
        # +3 plane-orientation values for aromatic side chains.
        in_dim=feat_dim*3 + self.dihedral_embed.get_out_dim(3) + 12 + 3
        self.out_mlp=nn.Sequential(nn.Linear(in_dim,feat_dim),nn.ReLU(),nn.Linear(feat_dim,feat_dim))

    def forward(self,batch):
        aa=batch["aa"]
        mask_res=batch["frame_mask"][:,:,0].bool()
        mask_pair=mask_res[:,:,None] & mask_res[:,None,:]
        pair_idx=aa[:,:,None]*self.max_aa_types + aa[:,None,:]
        f_id=self.aa_pair_embed(pair_idx)
        same=batch["chain_nb"][:,:,None] == batch["chain_nb"][:,None,:]
        rel=torch.clamp(batch["res_nb"][:,:,None]-batch["res_nb"][:,None,:],-self.max_relpos,self.max_relpos)
        f_rel=self.relpos_embed(rel+self.max_relpos)*same.unsqueeze(-1).float()
        d,dm=pairwise_distances(batch["pos_atoms"],batch["mask_atoms"])
        d=d/10.0
        c=F.softplus(self.aapair_to_distcoef(pair_idx))
        f_dist=self.distance_embed(torch.exp(-c*d*d)*dm.float())
        f_ang=self.dihedral_embed(pairwise_frame_angles(batch["frame_pos"]))
        f_dir=pairwise_directions_from_frame(batch["frame_pos"],batch["frame_mask"])
        f_plane=pair_normal_features(batch["sc_normal"],batch["sc_normal_mask"],batch["frame_pos"][:,:,0])
        out=self.out_mlp(torch.cat([f_id,f_rel,f_dist,f_ang,f_dir,f_plane],dim=-1))
        if "pretrain_mask" in batch:
            hidden = batch["pretrain_mask"]
            mask_pair = mask_pair & ~(hidden[:, :, None] | hidden[:, None, :])
        return out*mask_pair.unsqueeze(-1).float()


class ProteinGAEncoder(GAEncoder):
    def __init__(self,node_feat_dim,pair_feat_dim,num_layers,args,codebook_head=1):
        super().__init__(node_feat_dim,pair_feat_dim,num_layers,args,0,1,2,codebook_head)
