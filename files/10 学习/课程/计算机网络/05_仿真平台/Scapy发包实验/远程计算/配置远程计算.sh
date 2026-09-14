#!/usr/bin/env bash
set -euo pipefail

BASE="$HOME/gns3-compute"
CONFIG="$BASE/gns3_server.conf"
SECRETS="$BASE/secrets"
SERVICE_DIR="$HOME/.config/systemd/user"
SERVICE="$SERVICE_DIR/gns3-compute.service"

if [[ ! -x "$BASE/venv/bin/gns3server" ]]; then
  echo "缺少 $BASE/venv/bin/gns3server" >&2
  exit 1
fi
if [[ ! -x "$BASE/ubridge" ]]; then
  echo "缺少 $BASE/ubridge" >&2
  exit 1
fi

# Docker 用户本身等价于本机容器管理员；这里只给 uBridge 两项网络能力，
# 不把整个 GNS3 服务提升为 root。
docker run --rm --privileged -v "$BASE:/target" ubuntu:24.04 bash -lc \
  'apt-get update >/dev/null && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends libcap2-bin >/dev/null && setcap cap_net_admin,cap_net_raw=eip /target/ubridge'

mkdir -p \
  "$SECRETS" \
  "$SERVICE_DIR" \
  "$BASE/workspace/appliances" \
  "$BASE/workspace/configs" \
  "$BASE/workspace/images" \
  "$BASE/workspace/projects" \
  "$BASE/workspace/resources" \
  "$BASE/workspace/secrets" \
  "$BASE/workspace/symbols"
chmod 700 "$SECRETS"
umask 077

[[ -s "$SECRETS/jwt_secret" ]] || openssl rand -hex 32 > "$SECRETS/jwt_secret"
[[ -s "$SECRETS/admin_password" ]] || openssl rand -hex 24 > "$SECRETS/admin_password"
[[ -s "$SECRETS/compute_password" ]] || openssl rand -hex 24 > "$SECRETS/compute_password"

JWT_SECRET=$(<"$SECRETS/jwt_secret")
ADMIN_PASSWORD=$(<"$SECRETS/admin_password")
COMPUTE_PASSWORD=$(<"$SECRETS/compute_password")

cat > "$CONFIG" <<EOF
[Controller]
jwt_secret_key = $JWT_SECRET
jwt_algorithm = HS256
jwt_access_token_expire_minutes = 720
default_admin_username = netlab_remote
default_admin_password = $ADMIN_PASSWORD

[Server]
name = Ubuntu_Scapy_Remote_Compute
protocol = http
host = 0.0.0.0
port = 3081
enable_ssl = False
images_path = $BASE/workspace/images
projects_path = $BASE/workspace/projects
appliances_path = $BASE/workspace/appliances
symbols_path = $BASE/workspace/symbols
configs_path = $BASE/workspace/configs
resources_path = $BASE/workspace/resources
secrets_dir = $BASE/workspace/secrets
ubridge_path = $BASE/ubridge
compute_username = gns3_compute
compute_password = $COMPUTE_PASSWORD
enable_builtin_templates = False
install_builtin_appliances = False
hardware_virtualization_check = False
report_errors = False
EOF

cat > "$SERVICE" <<EOF
[Unit]
Description=GNS3 Ubuntu Scapy remote compute
After=network-online.target docker.service

[Service]
Type=simple
WorkingDirectory=$BASE
ExecStart=$BASE/venv/bin/gns3server --config $CONFIG --host 0.0.0.0 --port 3081 --log $BASE/gns3-compute.log
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF

chmod 600 "$CONFIG" "$SERVICE"
systemctl --user daemon-reload
loginctl enable-linger "$USER"
systemctl --user enable --now gns3-compute.service

echo "GNS3 远程计算服务已启动。"
echo "版本：$("$BASE/venv/bin/gns3server" --version 2>&1 | head -n 1)"
echo "监听：0.0.0.0:3081"
