#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PROJECT_ID="4df2b12d-16bb-4a74-a6b3-431d0430bd0c"
SENDER_ID="7f199b82-ca33-4608-a9a2-74b04c23108b"
RECEIVER_ID="82a7a3ac-cb35-455d-b2d8-27febb36e448"
CONTROLLER="http://127.0.0.1:3080"
CONFIG="$HOME/GNS3-NetLab/gns3_server.conf"
UTMCTL="/Applications/UTM.app/Contents/MacOS/utmctl"
UTM_VM_NAME="Linux"

echo "[1/5] 检查并启动 Ubuntu 虚拟机"
if ! ssh -o BatchMode=yes -o ConnectTimeout=3 vm 'true' 2>/dev/null; then
  if [[ ! -x "$UTMCTL" ]]; then
    echo "无法连接 Ubuntu，而且没有找到 UTM 命令行工具：$UTMCTL" >&2
    exit 1
  fi

  VM_UUID=$("$UTMCTL" list | awk -v name="$UTM_VM_NAME" '$3 == name {print $1; exit}')
  if [[ -z "$VM_UUID" ]]; then
    echo "UTM 中没有找到名为 $UTM_VM_NAME 的虚拟机。" >&2
    exit 1
  fi

  VM_STATE=$("$UTMCTL" status "$VM_UUID" 2>/dev/null || true)
  if [[ "$VM_STATE" != "started" && "$VM_STATE" != "starting" ]]; then
    "$UTMCTL" start "$VM_UUID"
  fi

  for _ in {1..90}; do
    if ssh -o BatchMode=yes -o ConnectTimeout=2 vm 'true' 2>/dev/null; then
      break
    fi
    sleep 1
  done
fi
ssh -o BatchMode=yes -o ConnectTimeout=5 vm 'true'
VM_HOST=$(ssh -G vm 2>/dev/null | awk '$1 == "hostname" {print $2; exit}')
if [[ -z "$VM_HOST" ]]; then
  echo "无法从 SSH 配置解析 vm 的地址。" >&2
  exit 1
fi

echo "[2/5] 启动 Ubuntu 端 GNS3 计算服务"
ssh vm 'systemctl --user start gns3-compute.service'
for _ in {1..15}; do
  curl -fsS "http://${VM_HOST}:3081/v3/version" >/dev/null 2>&1 && break
  sleep 1
done
curl -fsS "http://${VM_HOST}:3081/v3/version" >/dev/null

echo "[3/5] 检查 Scapy 镜像"
ssh vm 'docker image inspect netlab/scapy:2.7.0 >/dev/null'

echo "[4/5] 清理上次异常关机留下的实验容器"
if ! curl -fsS "$CONTROLLER/v3/version" >/dev/null 2>&1; then
  launchctl kickstart "gui/$(id -u)/local.netlab.gns3server"
  sleep 3
fi

PASSWORD=$(awk -F ' *= *' '/^default_admin_password *=/ {print $2}' "$CONFIG")
TOKEN=$(curl -fsS -X POST "$CONTROLLER/v3/access/users/authenticate" \
  -H 'Content-Type: application/json' \
  --data "$(jq -nc --arg u netlab --arg p "$PASSWORD" '{username:$u,password:$p}')" \
  | jq -r .access_token)
STATUS=$(curl -fsS "$CONTROLLER/v3/projects/$PROJECT_ID" \
  -H "Authorization: Bearer $TOKEN" | jq -r .status)
if [[ "$STATUS" == "opened" ]]; then
  curl -fsS -X POST "$CONTROLLER/v3/projects/$PROJECT_ID/close" \
    -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' --data '{}' >/dev/null
fi

ssh vm bash -s -- "$PROJECT_ID" <<'REMOTE'
set -euo pipefail
project_id=$1
for role in Sender Receiver; do
  container="GNS3.Scapy-${role}.${project_id}"
  if docker container inspect "$container" >/dev/null 2>&1; then
    container_state=$(docker container inspect --format '{{.State.Status}}' "$container")
    if [[ "$container_state" == "running" ]]; then
      docker container stop --time 3 "$container" >/dev/null
    fi
    docker container rm "$container" >/dev/null
  fi
done
REMOTE

echo "[5/5] 打开工程并启动 Sender / Receiver"
curl -fsS -X POST "$CONTROLLER/v3/projects/$PROJECT_ID/open" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data '{}' >/dev/null
for NODE_ID in "$SENDER_ID" "$RECEIVER_ID"; do
  curl -fsS -X POST "$CONTROLLER/v3/projects/$PROJECT_ID/nodes/$NODE_ID/start" \
    -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' --data '{}' >/dev/null
done
open -a GNS3

echo
echo "环境已就绪。GNS3 工程：05_Scapy自定义发包实验"
echo "说明文件：$ROOT/00_使用说明.md"
