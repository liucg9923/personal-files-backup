#!/bin/bash
# Prompt-DDG 训练运行脚本（自动激活 conda 环境 + 切换到 code 目录）
set -euo pipefail

REPO="/Users/liucg/Downloads/科研相关/科研仓库/baselines/Prompt-DDG"
LOG_DIR="/Users/liucg/Downloads/科研相关/科研仓库/logs"
TS=$(date +%Y%m%d_%H%M%S)
TAG="${1:-run}"
LOG="${LOG_DIR}/${TAG}_${TS}.log"

mkdir -p "${LOG_DIR}"
source /opt/homebrew/Caskroom/miniforge/base/etc/profile.d/conda.sh
conda activate prompt-ddg

cd "${REPO}/code"
echo "[$(date)] Starting Prompt-DDG training | tag=${TAG} | log=${LOG}"
echo "[config]" && cat "${REPO}/configs/param_configs.json"

# PYTHONUNBUFFERED so we can tail logs in real time
PYTHONUNBUFFERED=1 python -B train.py 2>&1 | tee "${LOG}"
