#!/usr/bin/env python3
"""Compatibility entry point for protein codebook pretraining."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pretrain_codebooks import main

if __name__ == "__main__":
    main(["--stage", "protein", *sys.argv[1:]])
