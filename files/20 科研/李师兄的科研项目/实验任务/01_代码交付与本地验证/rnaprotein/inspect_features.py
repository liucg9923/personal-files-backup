#!/usr/bin/env python3
import argparse
from pathlib import Path
import torch
from config import PROCESSED_DIR
ap=argparse.ArgumentParser();ap.add_argument("--dir",default=str(PROCESSED_DIR));a=ap.parse_args();fps=sorted(Path(a.dir).glob("*.pt"))
if not fps:raise SystemExit(f"No .pt in {a.dir}")
for fp in fps[:3]:
    b=torch.load(fp,map_location="cpu",weights_only=False);print("\n",fp.name,b["meta"])
    for side in ("protein","rna"):
        print(side)
        for k,v in b[side].items():print(" ",k,tuple(v.shape),v.dtype)
