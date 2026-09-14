#!/usr/bin/env bash
set -euo pipefail

echo "== Ubuntu 连接 =="
ssh -o ConnectTimeout=5 vm 'uname -m; python3 --version'

echo "== 远程 GNS3 =="
ssh vm 'systemctl --user is-active gns3-compute.service; curl -fsS http://127.0.0.1:3081/v3/version'
ssh vm 'getcap "$HOME/gns3-compute/ubridge" | grep -q "cap_net_admin,cap_net_raw=eip"'

echo
echo "== Docker 与 Scapy =="
ssh vm 'docker version --format "Docker {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"'
ssh vm 'docker run --rm --entrypoint python netlab/scapy:2.7.0 -c "import scapy; print(\"Scapy\", scapy.__version__)"'

echo "全部基础检查通过。"
