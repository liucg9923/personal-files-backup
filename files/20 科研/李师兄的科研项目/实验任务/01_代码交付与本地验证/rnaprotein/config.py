# -*- coding: utf-8 -*-
from pathlib import Path

HERE = Path(__file__).resolve().parent
COPRA_DATA = HERE.parent
PRA310_ROOT = COPRA_DATA / "PRA310"
PDB_DIR = PRA310_ROOT / "PDBs"
SPLIT_DIR = PRA310_ROOT / "splits"
PRA310_CSV = SPLIT_DIR / "PRA310.csv"
PRA201_CSV = SPLIT_DIR / "PRA201.csv"
# New schema: richer protein side-chain + RNA base/phosphate geometry.
# Keep it separate from the older 5-point/3-point tensors.
PROCESSED_DIR = PRA310_ROOT / "dual3d_interface256_rich"
RUNS_DIR = COPRA_DATA / "runs"
