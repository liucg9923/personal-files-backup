#!/usr/bin/env bash
set -Eeuo pipefail

CODE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_ROOT="${DATA_ROOT:-$(cd "${CODE_DIR}/.." && pwd)}"
FEATURE_DIR="${FEATURE_DIR:-${DATA_ROOT}/PRA310/dual3d_interface256_rich}"
OUT_ROOT="${OUT_ROOT:-${DATA_ROOT}/runs/optuna_4090_v3}"
PRETRAIN_ROOT="${PRETRAIN_ROOT:-/data/lizongming/DeepRSMA/CoPRA_data/runs/vq_final_20260920_000141_3293498}"
PRA201_PRETRAINED="${PRA201_PRETRAINED:-${PRETRAIN_ROOT}/PRA201/pretrain/pretrained_codebooks.pt}"
PRA310_PRETRAINED="${PRA310_PRETRAINED:-${PRETRAIN_ROOT}/PRA310/pretrain/pretrained_codebooks.pt}"
PYTHON_BIN="${PYTHON_BIN:-python}"
TRIALS="${TRIALS:-500}"
TIMEOUT_HOURS="${TIMEOUT_HOURS:-168}"
# A one-week run gives each dataset up to 84h (in-flight trials finish).
# TIMEOUT_HOURS=0 runs all 500 attempts on PRA201, then all 500 on PRA310.
PHASE_HOURS="$("${PYTHON_BIN}" -c 'import sys; h=float(sys.argv[1]); assert h>=0; print(h/2)' "${TIMEOUT_HOURS}")"
read -r -a GPUS <<< "${GPU_IDS:-0 1 2 3}"
read -r -a FOLD_IDS <<< "${FOLDS:-0 1 2 3 4}"
METRICS=(mse rmse scc pcc)
if [[ ${#GPUS[@]} -ne 4 ]]; then
    echo 'GPU_IDS must contain exactly four devices, e.g. GPU_IDS="0 1 2 3"' >&2
    exit 1
fi
for i in 0 1 2 3; do
    for ((j=i+1; j<4; j++)); do
        [[ "${GPUS[$i]}" != "${GPUS[$j]}" ]] || { echo 'GPU_IDS must be distinct' >&2; exit 1; }
    done
done
DRY_RUN=0
if [[ "${1:-}" == "--dry-run" ]]; then DRY_RUN=1; shift; fi
[[ $# -eq 0 ]] || { echo 'Usage: bash run_optuna_4gpu.sh [--dry-run]' >&2; exit 1; }
cd "${CODE_DIR}"

if [[ ${DRY_RUN} -eq 0 ]]; then
    "${PYTHON_BIN}" -c 'import optuna, torch, numpy, pandas, scipy; print("Optuna", optuna.__version__, "PyTorch", torch.__version__)'
    test -d "${FEATURE_DIR}"
    test -f "${PRA201_PRETRAINED}"
    test -f "${PRA310_PRETRAINED}"
    [[ "$(readlink -f "${PRA201_PRETRAINED}")" != "$(readlink -f "${PRA310_PRETRAINED}")" ]] || { echo 'PRA201 and PRA310 must use distinct pretrained checkpoint files' >&2; exit 1; }
    test -f "${DATA_ROOT}/PRA310/splits/PRA201.csv"
    test -f "${DATA_ROOT}/PRA310/splits/PRA310.csv"
    mkdir -p "${OUT_ROOT}/logs"
fi

pids=()
stop_workers() {
    trap '' INT TERM
    # Only signal currently running children; completed PIDs may have been reused.
    for pid in $(jobs -pr); do kill -TERM "${pid}" 2>/dev/null || true; done
    for pid in "${pids[@]}"; do wait "${pid}" 2>/dev/null || true; done
}
trap 'stop_workers; exit 130' INT TERM
trap 'stop_workers' EXIT

status=0
for dataset in PRA201 PRA310; do
    if [[ -f "${OUT_ROOT}/STOP" ]]; then echo "Global STOP found; no new dataset phase started"; break; fi
    echo "=== ${dataset}: four metrics on four GPUs; phase budget=${PHASE_HOURS} hours ==="
    for i in 0 1 2 3; do
        metric="${METRICS[$i]}"
        checkpoint="${PRA201_PRETRAINED}"
        if [[ "${dataset}" == PRA310 ]]; then checkpoint="${PRA310_PRETRAINED}"; fi
        command=("${PYTHON_BIN}" -u "${CODE_DIR}/tune_optuna.py"
            --dataset "${dataset}" --metric "${metric}" --gpu "${GPUS[$i]}"
            --data-root "${DATA_ROOT}" --processed-dir "${FEATURE_DIR}"
            --pretrained "${checkpoint}" --out-root "${OUT_ROOT}"
            --trials "${TRIALS}" --timeout-hours "${PHASE_HOURS}" --epochs 100
            --folds "${FOLD_IDS[@]}" --num-workers "${NUM_WORKERS:-0}"
            --threads "${THREADS:-2}" --eval-batch-size "${EVAL_BATCH_SIZE:-1}"
            --micro-batch-size "${MICRO_BATCH_SIZE:-2}" --activation-checkpointing --amp-dtype "${AMP_DTYPE:-auto}"
            --keep-checkpoints "${KEEP_CHECKPOINTS:-best}")
        if [[ "${NO_MICRO_BATCH_FALLBACK:-0}" == "1" ]]; then
            command+=(--no-oom-micro-fallback)
        fi
        if [[ ${DRY_RUN} -eq 1 ]]; then
            printf '%q ' "${command[@]}"; printf '\n'
        else
            log="${OUT_ROOT}/logs/${dataset}_${metric}.log"
            "${command[@]}" >> "${log}" 2>&1 &
            pids+=("$!")
            echo "Started ${dataset}/${metric}: GPU=${GPUS[$i]}, PID=$!, log=${log}"
        fi
    done
    # All four metrics in this dataset must finish before the next dataset starts.
    for pid in "${pids[@]}"; do
        if ! wait "${pid}"; then echo "Worker ${pid} failed; see study log" >&2; status=1; fi
    done
    pids=()
    if [[ ${status} -ne 0 ]]; then echo "${dataset} phase had errors; fix/resume before starting the next dataset" >&2; break; fi
done
exit "${status}"
