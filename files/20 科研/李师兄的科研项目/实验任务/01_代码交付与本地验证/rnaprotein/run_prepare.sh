#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python check_setup.py
python preprocess.py --patch-size 256
python inspect_features.py
