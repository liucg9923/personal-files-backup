#!/bin/bash
# Prompt-DDG 一键 setup：clone upstream + 创建 conda 环境 + 应用 patch
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UPSTREAM_DIR="${REPO_ROOT}/upstream"
ENV_NAME="prompt-ddg"

echo "[1/4] 检查 conda 是否可用"
if ! command -v conda &>/dev/null; then
  if [[ -f /opt/homebrew/Caskroom/miniforge/base/etc/profile.d/conda.sh ]]; then
    source /opt/homebrew/Caskroom/miniforge/base/etc/profile.d/conda.sh
  else
    echo "ERROR: 未找到 conda，请先装 miniforge: brew install --cask miniforge"
    exit 1
  fi
fi

echo "[2/4] 克隆 upstream（如不存在）"
if [[ ! -d "${UPSTREAM_DIR}/.git" ]]; then
  git clone https://github.com/LirongWu/Prompt-DDG.git "${UPSTREAM_DIR}"
else
  echo "  upstream 已存在，跳过 clone"
fi

echo "[3/4] 应用我们的 MPS / macOS 兼容 patch"
cd "${UPSTREAM_DIR}"
# 幂等：先尝试 reverse apply 检测是否已应用
if git apply --reverse --check "${REPO_ROOT}/patches/mps_macos_compat.patch" 2>/dev/null; then
  echo "  patch 已应用，跳过"
else
  git apply "${REPO_ROOT}/patches/mps_macos_compat.patch"
  echo "  patch 应用成功"
fi

echo "[4/4] 创建/检查 conda 环境"
if conda env list | grep -q "^${ENV_NAME} "; then
  echo "  环境 ${ENV_NAME} 已存在，跳过创建"
else
  conda create -n "${ENV_NAME}" -c conda-forge python=3.11 pip -y
fi
conda activate "${ENV_NAME}"
pip install --quiet torch numpy pandas scikit-learn biopython tqdm easydict pyyaml matplotlib

echo ""
echo "✅ Setup 完成。下一步："
echo "    ./run.sh sanity   # 30 min 验证"
echo "    ./run.sh mini     # 7 h 训练（建议晚上挂机 + caffeinate -dimsu）"
echo "    ./run.sh full     # 38 h（建议 5090）"
