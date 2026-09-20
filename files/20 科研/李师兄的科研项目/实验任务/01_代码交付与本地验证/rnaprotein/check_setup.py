#!/usr/bin/env python3
from pathlib import Path
import importlib.util
import pandas as pd
import torch
from argparse import Namespace
from config import *
from model import PRAHierarchicalJointRegressor

print("RICH HIERARCHICAL JOINT PACKAGE CHECK")
for n,p in [("PRA310_ROOT",PRA310_ROOT),("PDB_DIR",PDB_DIR),("PRA310_CSV",PRA310_CSV),("PRA201_CSV",PRA201_CSV),("PROCESSED_DIR",PROCESSED_DIR)]:print(f"{n}: {p} exists={Path(p).exists()}")
print("\nDependencies")
for m in ["numpy","pandas","scipy","Bio","torch"]:print(m,bool(importlib.util.find_spec(m)))
for name,p in [("PRA310",PRA310_CSV),("PRA201",PRA201_CSV)]:
    if Path(p).exists():
        df=pd.read_csv(p);print(f"\n{name}: rows={len(df)} folds={[c for c in df.columns if c.startswith('fold_')]}")
args=Namespace(node_feat_dim=64,pair_feat_dim=32,joint_pair_feat_dim=16,branch_layers=1,joint_layers=1,cutoff=15.0,knn=5,mask_ratio=.15)
model=PRAHierarchicalJointRegressor(args,mlp_hidden=64)
pc=model.parameter_counts()
print(f"\nModel instantiate: OK, total parameters={pc['total']:,}, trainable={pc['trainable']:,}")
print("Parameter breakdown:", {k:f"{v:,}" for k,v in pc.items() if k not in ("total","trainable")})
print("Architecture: Protein GA / RNA GA -> block-separated [hP,0]/[0,hR] -> shared projection -> joint interface GA -> Mean+Max -> ΔG")
print("Rich protein points: N,CA,C,O,CB,SC_CENTER,SC_FUNC1,SC_FUNC2 + chi1..4 + aromatic normal")
print("Rich RNA points: P,OP1,OP2,C4',C1',N1/N9,BASE_CENTER,BASE_EDGE + 7 torsions + base normal")
print("CUDA:",torch.cuda.is_available(),torch.cuda.device_count())
