# -*- coding: utf-8 -*-
from pathlib import Path
import pandas as pd
import torch
from torch.utils.data import Dataset
from config import PROCESSED_DIR


def label_col(df):
    for c in ("△G(kcal/mol)","ΔG(kcal/mol)","dG","DG","label"):
        if c in df.columns:return c
    raise KeyError(f"Cannot find ΔG label in {df.columns.tolist()}")


class PRADataset(Dataset):
    def __init__(self,df,root=str(PROCESSED_DIR)):
        self.df=df.reset_index(drop=True).copy();self.root=Path(root);self.yc=label_col(self.df);self.cache={}
        miss=[p for p in self.df["PDB"].astype(str).str.strip() if not (self.root/f"{p}.pt").exists()]
        if miss:raise FileNotFoundError(f"{len(miss)} processed structures missing; first={miss[:10]}")
    def __len__(self):return len(self.df)
    def __getitem__(self,i):
        row=self.df.iloc[i];pid=str(row["PDB"]).strip()
        if pid not in self.cache:self.cache[pid]=torch.load(self.root/f"{pid}.pt",map_location="cpu",weights_only=False)
        b=self.cache[pid]
        if b.get("meta",{}).get("feature_schema")!="rich8_branch_then_joint_v1":raise RuntimeError(f"{pid}.pt uses old feature schema; rerun preprocess.py for rich features")
        return b["protein"],b["rna"],float(row[self.yc]),pid,b["meta"]


def alloc_p(B,L):
    return {
        "aa":torch.zeros(B,L,dtype=torch.long),"pos_atoms":torch.full((B,L,8,3),1e4),"mask_atoms":torch.zeros(B,L,8,dtype=torch.bool),
        "frame_pos":torch.full((B,L,3,3),1e4),"frame_mask":torch.zeros(B,L,3,dtype=torch.bool),
        "sc_normal":torch.zeros(B,L,3),"sc_normal_mask":torch.zeros(B,L,dtype=torch.bool),
        "phi":torch.zeros(B,L),"psi":torch.zeros(B,L),"omega":torch.zeros(B,L),
        "phi_mask":torch.zeros(B,L,dtype=torch.bool),"psi_mask":torch.zeros(B,L,dtype=torch.bool),"omega_mask":torch.zeros(B,L,dtype=torch.bool),
        "chi":torch.zeros(B,L,4),"chi_mask":torch.zeros(B,L,4,dtype=torch.bool),
        "res_nb":torch.zeros(B,L,dtype=torch.long),"chain_nb":torch.zeros(B,L,dtype=torch.long),"mut_flag":torch.zeros(B,L,dtype=torch.long)
    }


def alloc_r(B,L):
    return {
        "nt":torch.zeros(B,L,dtype=torch.long),"pos_atoms":torch.full((B,L,8,3),1e4),"mask_atoms":torch.zeros(B,L,8,dtype=torch.bool),
        "frame_pos":torch.full((B,L,3,3),1e4),"frame_mask":torch.zeros(B,L,3,dtype=torch.bool),
        "base_normal":torch.zeros(B,L,3),"base_normal_mask":torch.zeros(B,L,dtype=torch.bool),
        "torsion":torch.zeros(B,L,7),"torsion_mask":torch.zeros(B,L,7,dtype=torch.bool),
        "res_nb":torch.zeros(B,L,dtype=torch.long),"chain_nb":torch.zeros(B,L,dtype=torch.long),
        "pair_map":torch.full((B,L),-1,dtype=torch.long),"is_dna":torch.zeros(B,L,dtype=torch.long)
    }


def collate(samples):
    B=len(samples);Lp=max(16,max(s[0]["aa"].shape[0] for s in samples));Lr=max(16,max(s[1]["nt"].shape[0] for s in samples))
    p=alloc_p(B,Lp);r=alloc_r(B,Lr)
    for i,(pp,rr,_,_,_) in enumerate(samples):
        lp=pp["aa"].shape[0];lr=rr["nt"].shape[0]
        for k,v in pp.items():p[k][i,:lp]=v
        for k,v in rr.items():
            if k in r:r[k][i,:lr]=v
    y=torch.tensor([s[2] for s in samples],dtype=torch.float32)
    meta={"pdb":[s[3] for s in samples],"interface":[s[4] for s in samples]}
    return p,r,y,meta


def move(b,dev):return {k:(v.to(dev,non_blocking=True) if torch.is_tensor(v) else v) for k,v in b.items()}
