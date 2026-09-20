# -*- coding: utf-8 -*-
import torch
import torch.nn as nn
import torch.nn.functional as F

from encoders import ProteinNodeEncoder, RNANodeEncoder, MeanMaxPool
from joint_modules import JointPairEncoder, JointGAEncoder
from vq import VectorQuantizer


class PRAHierarchicalJointRegressor(nn.Module):
    """
    Stage 1: protein branch GA + RNA branch GA.
    Stage 2: modality-separated block latent space:
             protein -> [h_p, 0], RNA -> [0, h_r] (2F dims),
             then a shared 2F->F joint projection.
    Stage 3: pack both into one <=256-node interface graph and run Joint GA.
    Stage 4: joint Mean+Max pooling -> affinity MLP.

    The block latent explicitly prevents protein and RNA branch dimensions from
    being treated as if they already had identical semantics before the joint
    projection learns how to align them.
    """
    def __init__(self, args, mlp_hidden=128, dropout=0.1):
        super().__init__()
        Fdim = args.node_feat_dim
        self.node_feat_dim = Fdim
        self.model_args = {k: getattr(args, k) for k in (
            "node_feat_dim", "pair_feat_dim", "joint_pair_feat_dim", "branch_layers",
            "joint_layers", "cutoff", "knn")}
        self.model_args.update(codebook_size=getattr(args, "codebook_size", 256),
                               vq_normalize=getattr(args, "vq_normalize", False))

        self.protein_encoder = ProteinNodeEncoder(args)
        self.rna_encoder = RNANodeEncoder(args)

        # Structural vocabularies (Prompt-DDG style)
        self.protein_vq = VectorQuantizer(Fdim, self.model_args["codebook_size"], normalize=self.model_args["vq_normalize"])
        self.rna_vq = VectorQuantizer(Fdim, self.model_args["codebook_size"], normalize=self.model_args["vq_normalize"])

        # Explicit modality-separated latent:
        # protein = [h_p, 0], RNA = [0, h_r], each 2F dimensional.
        # A shared projection then maps the block-sparse representation to the
        # common F-dimensional space consumed by the Joint GA.
        self.joint_input_projection = nn.Sequential(
            nn.Linear(Fdim * 2, Fdim),
            nn.ReLU(),
        )

        # Keep a small explicit modality identity signal even after projection.
        self.modality_embed = nn.Embedding(2, Fdim)
        self.pre_joint_norm = nn.LayerNorm(Fdim)

        self.joint_pair = JointPairEncoder(args.joint_pair_feat_dim, num_points=8)
        self.joint_ga = JointGAEncoder(
            Fdim, args.joint_pair_feat_dim, args.joint_layers, args
        )
        self.complex_vq = VectorQuantizer(Fdim, self.model_args["codebook_size"], normalize=self.model_args["vq_normalize"])

        self.pool = MeanMaxPool()
        self.head = nn.Sequential(
            nn.Linear(Fdim * 2, mlp_hidden),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(mlp_hidden, max(32, mlp_hidden // 2)),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(max(32, mlp_hidden // 2), 1),
        )

    @staticmethod
    def _count_valid(b):
        return b["frame_mask"][:, :, 0].sum(-1).long()

    def _pack_joint(self, hp, hr, pb, rb):
        B = hp.shape[0]
        npv = self._count_valid(pb)
        nrv = self._count_valid(rb)
        lengths = npv + nrv
        L = int(lengths.max().item())
        Fdim = hp.shape[-1]

        h_out = []
        # Geometry is fixed input, so allocation/copy is fine. h uses cat+pad
        # to keep gradients all the way back to both branch encoders.
        pos = pb["pos_atoms"].new_full((B, L, 8, 3), 1e4)
        mask = torch.zeros((B, L, 8), dtype=torch.bool, device=hp.device)
        frame = pb["frame_pos"].new_full((B, L, 3, 3), 1e4)
        fmask = torch.zeros((B, L, 3), dtype=torch.bool, device=hp.device)
        chain = torch.zeros((B, L), dtype=torch.long, device=hp.device)
        res = torch.zeros((B, L), dtype=torch.long, device=hp.device)
        mod = torch.zeros((B, L), dtype=torch.long, device=hp.device)
        normal = pb["sc_normal"].new_zeros((B, L, 3))
        nmask = torch.zeros((B, L), dtype=torch.bool, device=hp.device)
        corruption = torch.zeros((B, L), dtype=torch.bool, device=hp.device)

        for b in range(B):
            np_i = int(npv[b])
            nr_i = int(nrv[b])
            n = np_i + nr_i

            hp_i = hp[b, :np_i]
            hr_i = hr[b, :nr_i]

            # IMPORTANT: explicit disjoint feature slots before joint fusion.
            # Protein: [protein latent | zeros]
            # RNA:     [zeros          | RNA latent]
            p_block = torch.cat([hp_i, torch.zeros_like(hp_i)], dim=-1)
            r_block = torch.cat([torch.zeros_like(hr_i), hr_i], dim=-1)
            hs = torch.cat([p_block, r_block], dim=0)  # [n, 2F]
            h_out.append(F.pad(hs, (0, 0, 0, L - n)))

            pos[b, :np_i] = pb["pos_atoms"][b, :np_i]
            pos[b, np_i:n] = rb["pos_atoms"][b, :nr_i]
            mask[b, :np_i] = pb["mask_atoms"][b, :np_i]
            mask[b, np_i:n] = rb["mask_atoms"][b, :nr_i]
            frame[b, :np_i] = pb["frame_pos"][b, :np_i]
            frame[b, np_i:n] = rb["frame_pos"][b, :nr_i]
            fmask[b, :np_i] = pb["frame_mask"][b, :np_i]
            fmask[b, np_i:n] = rb["frame_mask"][b, :nr_i]
            chain[b, :np_i] = pb["chain_nb"][b, :np_i]
            chain[b, np_i:n] = rb["chain_nb"][b, :nr_i] + 1000
            res[b, :np_i] = pb["res_nb"][b, :np_i]
            res[b, np_i:n] = rb["res_nb"][b, :nr_i]
            mod[b, np_i:n] = 1
            normal[b, :np_i] = pb["sc_normal"][b, :np_i]
            normal[b, np_i:n] = rb["base_normal"][b, :nr_i]
            nmask[b, :np_i] = pb["sc_normal_mask"][b, :np_i]
            nmask[b, np_i:n] = rb["base_normal_mask"][b, :nr_i]
            if "pretrain_mask" in pb:
                corruption[b, :np_i] = pb["pretrain_mask"][b, :np_i]
            if "pretrain_mask" in rb:
                corruption[b, np_i:n] = rb["pretrain_mask"][b, :nr_i]

        # [B,L,2F] -> shared learned alignment -> [B,L,F]
        h_block = torch.stack(h_out, dim=0)
        h = self.joint_input_projection(h_block)
        h = self.pre_joint_norm(h + self.modality_embed(mod))

        joint = {
            "pos_atoms": pos,
            "mask_atoms": mask,
            "frame_pos": frame,
            "frame_mask": fmask,
            "chain_nb": chain,
            "res_nb": res,
            "modality": mod,
            "plane_normal": normal,
            "plane_normal_mask": nmask,
            "pretrain_mask": corruption,
        }
        return h, joint

    def forward(self, pb, rb):
        hp = self.protein_encoder(pb)
        hr = self.rna_encoder(rb)

        # query modality structural vocabularies
        qp, self.protein_vq_index, self.protein_vq_loss = self.protein_vq(hp, pb["frame_mask"][:, :, 0])
        qr, self.rna_vq_index, self.rna_vq_loss = self.rna_vq(hr, rb["frame_mask"][:, :, 0])
        hp = hp + qp
        hr = hr + qr
        h, j = self._pack_joint(hp, hr, pb, rb)
        z = self.joint_pair(j)
        h = self.joint_ga(j, h, z)

        # interface structural vocabulary
        qc, self.complex_vq_index, self.complex_vq_loss = self.complex_vq(h, j["frame_mask"][:, :, 0])
        h = h + qc

        pooled = self.pool(h, j["frame_mask"][:, :, 0])
        return self.head(pooled).squeeze(-1)

    def trainable_parameters(self):
        return [p for p in self.parameters() if p.requires_grad]

    def parameter_counts(self):
        """Return total/trainable counts plus major-module breakdown."""
        def nparams(module):
            return sum(p.numel() for p in module.parameters())

        return {
            "total": sum(p.numel() for p in self.parameters()),
            "trainable": sum(p.numel() for p in self.parameters() if p.requires_grad),
            "protein_encoder": nparams(self.protein_encoder),
            "rna_encoder": nparams(self.rna_encoder),
            "joint_input_projection": nparams(self.joint_input_projection),
            "modality_embed_and_norm": nparams(self.modality_embed) + nparams(self.pre_joint_norm),
            "joint_pair": nparams(self.joint_pair),
            "joint_ga": nparams(self.joint_ga),
            "affinity_head": nparams(self.head),
        }


# Keep the old class name so old training scripts/imports do not break.
PRADual3DRegressor = PRAHierarchicalJointRegressor
