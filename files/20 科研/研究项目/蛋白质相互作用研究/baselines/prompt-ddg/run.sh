#!/bin/bash
# 启动 Prompt-DDG 训练。用法：./run.sh {sanity|mini|full}
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UPSTREAM_DIR="${REPO_ROOT}/upstream"
LOG_DIR="${REPO_ROOT}/runs"
ENV_NAME="prompt-ddg"

CONFIG_TAG="${1:-sanity}"
CONFIG_FILE="${REPO_ROOT}/configs/${CONFIG_TAG}.json"

if [[ ! -f "${CONFIG_FILE}" ]]; then
  echo "ERROR: 找不到配置 ${CONFIG_FILE}"
  echo "可用配置: $(ls "${REPO_ROOT}/configs/" | sed 's/\.json$//' | tr '\n' ' ')"
  exit 1
fi

mkdir -p "${LOG_DIR}"
TS=$(date +%Y%m%d_%H%M%S)
LOG="${LOG_DIR}/${CONFIG_TAG}_${TS}.log"

# 把目标配置注入 upstream（上游硬编码读 ../configs/param_configs.json）
cp "${CONFIG_FILE}" "${UPSTREAM_DIR}/configs/param_configs.json"

source /opt/homebrew/Caskroom/miniforge/base/etc/profile.d/conda.sh
conda activate "${ENV_NAME}"

cd "${UPSTREAM_DIR}/code"
echo "[$(date)] tag=${CONFIG_TAG}  log=${LOG}"
echo "[config]"; cat "${CONFIG_FILE}"
echo ""

# caffeinate 阻止 macOS 睡眠（仅在长任务时建议）
if [[ "${CONFIG_TAG}" == "full" || "${CONFIG_TAG}" == "mini" ]]; then
  PYTHONUNBUFFERED=1 caffeinate -dimsu python -B train.py 2>&1 | tee "${LOG}"
else
  PYTHONUNBUFFERED=1 python -B train.py 2>&1 | tee "${LOG}"
fi
