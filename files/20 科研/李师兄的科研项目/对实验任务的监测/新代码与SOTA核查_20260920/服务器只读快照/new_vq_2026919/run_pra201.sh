#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
DATASETS=PRA201 bash ./run_vq_full.sh "$@"
