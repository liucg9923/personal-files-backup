#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python train.py --dataset PRA310 --epochs 300 --patience 50 --batch-size 8 --eval-batch-size 8 --gpu 0 "$@"
