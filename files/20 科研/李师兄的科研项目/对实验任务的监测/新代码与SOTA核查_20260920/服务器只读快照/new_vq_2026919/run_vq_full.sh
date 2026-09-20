#!/usr/bin/env bash
set -Eeuo pipefail

# 最终实验入口：PRA201 和 PRA310 各自从随机初始化开始预训练 VQ，
# 之后分别做五折下游训练。全程前台运行，不使用 nohup。
CODE_DIR="${CODE_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
DATA_ROOT="${DATA_ROOT:-$(cd "${CODE_DIR}/.." && pwd)}"
FEATURE_DIR="${FEATURE_DIR:-${DATA_ROOT}/PRA310/dual3d_interface256_rich}"

# 可通过环境变量覆盖；默认使用服务器的物理 6 号 GPU。
GPU_ID="${GPU_ID:-6}"
DATASETS="${DATASETS:-PRA201 PRA310}"
BATCH_SIZE="${BATCH_SIZE:-2}"
PRETRAIN_EPOCHS="${PRETRAIN_EPOCHS:-500}"
FINETUNE_EPOCHS="${FINETUNE_EPOCHS:-300}"
PATIENCE="${PATIENCE:-50}"
SEED="${SEED:-42}"
# 之前 0.1 时 VQ 梯度过弱；0.5 保持重建为主，同时让码本实际跟随编码器。
VQ_WEIGHT="${VQ_WEIGHT:-0.5}"

export CUDA_VISIBLE_DEVICES="${GPU_ID}"
export PYTHONUNBUFFERED=1

cd "${CODE_DIR}"

# 检查运行环境和输入文件。
test -f pretrain_joint.py
test -f train.py
test -f "${DATA_ROOT}/PRA310/splits/PRA310.csv"
test -f "${DATA_ROOT}/PRA310/splits/PRA201.csv"
test -d "${FEATURE_DIR}"

python - <<'PY'
import torch
import numpy, pandas, scipy, Bio
assert torch.cuda.is_available(), "当前 Python 环境无法使用 CUDA"
print("PyTorch:", torch.__version__)
print("GPU:", torch.cuda.get_device_name(0))
PY

# 每次创建独立目录，绝不覆盖历史结果。
RUN_ROOT="${RUN_ROOT:-${DATA_ROOT}/runs/vq_final_$(date +%Y%m%d_%H%M%S)_$$}"
if [[ -e "${RUN_ROOT}" ]]; then
    echo "输出目录已存在，拒绝覆盖：${RUN_ROOT}" >&2
    exit 1
fi
mkdir -p "${RUN_ROOT}"
exec > >(tee -a "${RUN_ROOT}/run.log") 2>&1

trap 'echo "训练失败，行号：${LINENO}；请查看上方错误。"' ERR
echo "本次总输出目录：${RUN_ROOT}"
echo "物理 GPU：${GPU_ID}（进程内显示为 cuda:0）"
echo "预训练：单阶段、所有结构、${PRETRAIN_EPOCHS} epochs；下游：${FINETUNE_EPOCHS} epochs、每 epoch train 后 val。"

for DATASET in ${DATASETS}; do
    case "${DATASET}" in
        PRA201|PRA310) ;;
        *) echo "DATASETS 只能包含 PRA201 或 PRA310，收到：${DATASET}"; exit 1 ;;
    esac

    DATASET_DIR="${RUN_ROOT}/${DATASET}"
    mkdir -p "${DATASET_DIR}"
    CSV="${DATA_ROOT}/PRA310/splits/${DATASET}.csv"

    echo
    echo "========== ${DATASET}: 独立 VQ 预训练 =========="
    # 此处只读取 PDB 列：PRA201 用全部 201 个结构，PRA310 用全部 310 个结构；
    # 不读取 fold/train/val 或 ΔG 标签。
    python -u pretrain_joint.py \
        --csv "${CSV}" \
        --processed-dir "${FEATURE_DIR}" \
        --device cuda:0 \
        --epochs "${PRETRAIN_EPOCHS}" \
        --batch-size "${BATCH_SIZE}" \
        --num-workers 0 \
        --encoder-lr 1e-4 \
        --lr 1e-3 \
        --mask-ratio 0.15 \
        --noise-std 1.0 \
        --vq-weight "${VQ_WEIGHT}" \
        --vq-normalize \
        --codebook-size 256 \
        --checkpoint-interval 10 \
        --seed "${SEED}" \
        --out-dir "${DATASET_DIR}/pretrain" \
        2>&1 | tee "${DATASET_DIR}/pretrain.log"

    CHECKPOINT="${DATASET_DIR}/pretrain/pretrained_codebooks.pt"
    test -f "${CHECKPOINT}"
    test -f "${DATASET_DIR}/pretrain/vq_codebooks.pt"

    echo
    echo "========== ${DATASET}: 五折下游训练 =========="
    # load_for_finetuning 会冻结三个 VQ 码本；编码器、联合模块和随机 ΔG 头参与训练。
    python -u train.py \
        --dataset "${DATASET}" \
        --csv "${CSV}" \
        --processed-dir "${FEATURE_DIR}" \
        --pretrained "${CHECKPOINT}" \
        --gpu 0 \
        --folds 0 1 2 3 4 \
        --epochs "${FINETUNE_EPOCHS}" \
        --patience "${PATIENCE}" \
        --batch-size "${BATCH_SIZE}" \
        --eval-batch-size "${BATCH_SIZE}" \
        --num-workers 0 \
        --lr 1e-4 \
        --weight-decay 3e-6 \
        --amp \
        --seed "${SEED}" \
        --out-dir "${DATASET_DIR}/finetune" \
        2>&1 | tee "${DATASET_DIR}/finetune.log"

    echo "${DATASET} 完成：${DATASET_DIR}"
    echo "  VQ + 预训练模型：${DATASET_DIR}/pretrain/pretrained_codebooks.pt"
    echo "  单独 VQ 码本：${DATASET_DIR}/pretrain/vq_codebooks.pt"
    echo "  五折模型：${DATASET_DIR}/finetune/fold_*/best_model.pt"
    echo "  汇总：${DATASET_DIR}/finetune/summary.json"
done

echo "全部训练完成：${RUN_ROOT}"
