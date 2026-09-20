# -*- coding: utf-8 -*-
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from layers import LayerNorm
from geometry import construct_3d_basis, angstrom_to_nm, local_to_global, global_to_local


def _heads(x, n_heads, n_ch):
    return x.view(*list(x.shape[:-1]), n_heads, n_ch)


def _masked_alpha(logits, mask, inf=1e5):
    m = mask.unsqueeze(-1)
    z = torch.where(m, logits, logits - inf)
    a = torch.softmax(z, dim=2)
    return torch.where(m, a, torch.zeros_like(a))


class GABlock(nn.Module):
    def __init__(self, node_feat_dim, pair_feat_dim, codebook_head=1,
                 hidden_dim=32, num_points=8, num_heads=8, bias=False):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_points = num_points
        self.num_heads = num_heads
        self.proj_query = nn.Linear(node_feat_dim, hidden_dim*num_heads, bias=bias)
        self.proj_key = nn.Linear(node_feat_dim, hidden_dim*num_heads, bias=bias)
        self.proj_value = nn.Linear(node_feat_dim, hidden_dim*num_heads, bias=bias)
        self.proj_pair = nn.Linear(pair_feat_dim, num_heads, bias=bias)
        self.spatial_coef = nn.Parameter(torch.full([1,1,1,num_heads], float(np.log(np.exp(1.)-1.))))
        self.proj_query_point = nn.Linear(node_feat_dim, num_points*num_heads*3, bias=bias)
        self.proj_key_point = nn.Linear(node_feat_dim, num_points*num_heads*3, bias=bias)
        self.proj_value_point = nn.Linear(node_feat_dim, num_points*num_heads*3, bias=bias)
        in_dim = num_heads*pair_feat_dim + num_heads*hidden_dim + num_heads*num_points
        self.mlp_transition_1 = nn.Linear(in_dim, node_feat_dim)
        self.layer_norm_1 = LayerNorm(node_feat_dim)
        self.mlp_transition_2 = nn.Sequential(
            nn.Linear(node_feat_dim,node_feat_dim), nn.ReLU(),
            nn.Linear(node_feat_dim,node_feat_dim), nn.ReLU(),
            nn.Linear(node_feat_dim,node_feat_dim*codebook_head),
        )
        self.layer_norm_2 = LayerNorm(node_feat_dim*codebook_head)

    def attention_logits(self, R, t, x, z):
        q = _heads(self.proj_query(x), self.num_heads, self.hidden_dim)
        k = _heads(self.proj_key(x), self.num_heads, self.hidden_dim)
        logits_node = (q.unsqueeze(2) * k.unsqueeze(1) * (1/np.sqrt(self.hidden_dim))).sum(-1)
        logits_pair = self.proj_pair(z)
        qp = _heads(self.proj_query_point(x), self.num_heads*self.num_points, 3)
        kp = _heads(self.proj_key_point(x), self.num_heads*self.num_points, 3)
        qp = local_to_global(R,t,qp).reshape(x.shape[0],x.shape[1],self.num_heads,-1)
        kp = local_to_global(R,t,kp).reshape(x.shape[0],x.shape[1],self.num_heads,-1)
        sq = ((qp.unsqueeze(2)-kp.unsqueeze(1))**2).sum(-1)
        gamma = F.softplus(self.spatial_coef)
        logits_spatial = sq * ((-gamma*np.sqrt(2/(9*self.num_points)))/2)
        return (logits_node + logits_pair + logits_spatial) * np.sqrt(1/3)

    def node_aggregation(self, alpha, R, t, x, z):
        v = _heads(self.proj_value(x), self.num_heads, self.hidden_dim)
        feat_node = (alpha.unsqueeze(-1)*v.unsqueeze(1)).sum(2).reshape(x.shape[0],x.shape[1],-1)
        feat_pair = (alpha.unsqueeze(-1)*z.unsqueeze(-2)).sum(2).reshape(x.shape[0],x.shape[1],-1)
        vp = _heads(self.proj_value_point(x), self.num_heads*self.num_points, 3)
        vp = local_to_global(R,t,vp).reshape(x.shape[0],x.shape[1],self.num_heads,self.num_points,3)
        fs = (alpha.unsqueeze(-1).unsqueeze(-1)*vp.unsqueeze(1)).sum(2)
        fs = global_to_local(R,t,fs).norm(dim=-1).reshape(x.shape[0],x.shape[1],-1)
        return torch.cat([feat_node,feat_pair,fs],dim=-1)

    def forward(self,R,t,x,z,intra_mask,inter_mask):
        logits = self.attention_logits(R,t,x,z)
        ci = intra_mask.sum((1,2)).float(); ce = inter_mask.sum((1,2)).float()
        ratio = (ci/(ci+ce).clamp(min=1.0)).view(-1,1,1,1)
        alpha = _masked_alpha(logits,intra_mask)*ratio + _masked_alpha(logits,inter_mask)*(1-ratio)
        agg = self.node_aggregation(alpha,R,t,x,z)
        feats = self.layer_norm_1(x + self.mlp_transition_1(agg))
        out = self.mlp_transition_2(feats)
        if feats.shape[-1] == out.shape[-1]:
            return self.layer_norm_2(feats+out)
        return self.layer_norm_2(out)


class GAEncoder(nn.Module):
    """
    Works with either legacy pos_atoms local frames or an explicit frame_pos tensor.
    Explicit frame_pos is [anchor, frame_point_1, frame_point_2].
    """
    def __init__(self, node_feat_dim, pair_feat_dim, num_layers, args,
                 anchor_idx=0, p1_idx=1, p2_idx=2, codebook_head=1):
        super().__init__()
        self.blocks = nn.ModuleList([
            GABlock(node_feat_dim,pair_feat_dim,
                    codebook_head=(codebook_head if i==num_layers-1 else 1))
            for i in range(num_layers)
        ])
        self.args=args
        self.anchor_idx=int(anchor_idx); self.p1_idx=int(p1_idx); self.p2_idx=int(p2_idx)

    def _frame(self,batch):
        if "frame_pos" in batch:
            fp=batch["frame_pos"]; fm=batch["frame_mask"]
            return fp[:,:,0], fp[:,:,1], fp[:,:,2], fm[:,:,0].bool()
        pos=batch["pos_atoms"]; mask=batch["mask_atoms"]
        return pos[:,:,self.anchor_idx],pos[:,:,self.p1_idx],pos[:,:,self.p2_idx],mask[:,:,self.anchor_idx].bool()

    def edge_construction(self,batch,cutoff=None,K=None):
        cutoff=float(self.args.cutoff if cutoff is None else cutoff)
        K=int(self.args.knn if K is None else K)
        anchor,_,_,mask_res=self._frame(batch)
        mask_pair = mask_res[:,:,None] & mask_res[:,None,:]
        same = batch["chain_nb"][:,:,None] == batch["chain_nb"][:,None,:]
        diff = ~same
        seqd = torch.abs(batch["res_nb"][:,:,None]-batch["res_nb"][:,None,:])
        seq_mask = ((seqd==1) | (seqd==2)) & same
        dist = torch.linalg.norm(anchor[:,:,None]-anchor[:,None,:],dim=-1)
        rball = dist < cutoff
        masked = dist.masked_fill(~mask_pair, float("inf"))
        k = min(K+1, masked.shape[-1])
        kth = torch.topk(masked,k=k,dim=-1,largest=False).values[..., -1:]
        knn = dist <= kth
        intra = (rball | knn | seq_mask) & same & mask_pair
        inter = (rball | knn) & diff & mask_pair
        return intra,inter

    def forward(self,batch,h,z):
        anchor,p1,p2,_=self._frame(batch)
        R=construct_3d_basis(anchor,p1,p2)
        t=angstrom_to_nm(anchor)
        intra,inter=self.edge_construction(batch)
        for block in self.blocks:
            h=block(R,t,h,z,intra,inter)
        return h
