#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo "run_pretrain.sh 已停用。请用 run_vq_full.sh；它会执行最终的单阶段 VQ 预训练和下游五折训练。" >&2
exit 2
