#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
CONTEXT=$(cd -- "$SCRIPT_DIR/../构建镜像" && pwd)

docker build --pull --tag netlab/scapy:2.7.0 "$CONTEXT"
docker image inspect netlab/scapy:2.7.0 --format '镜像={{.RepoTags}} 架构={{.Architecture}} 大小={{.Size}}'
