#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python pretrain_codebooks.py --stage all "$@"
