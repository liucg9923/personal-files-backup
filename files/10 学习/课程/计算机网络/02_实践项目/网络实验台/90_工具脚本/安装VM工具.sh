#!/usr/bin/env bash
set -euo pipefail

mode="${1:-base}"

if ! command -v apt >/dev/null 2>&1; then
  echo "This installer is for Ubuntu/Debian inside the VM."
  exit 1
fi

base_packages=(
  build-essential
  ca-certificates
  cmake
  conntrack
  curl
  dnsutils
  ethtool
  gdb
  git
  hping3
  iperf3
  iproute2
  iptables
  iputils-ping
  jq
  mtr
  ncat
  net-tools
  netcat-openbsd
  nftables
  nmap
  pkg-config
  python3
  python3-pip
  python3-scapy
  python3-venv
  socat
  tcpdump
  traceroute
  tree
  tshark
  wget
  whois
)

mininet_packages=(
  mininet
  openvswitch-switch
)

docker_packages=(
  docker.io
  docker-compose-v2
)

advanced_packages=(
  bpfcc-tools
  bpftrace
  linux-tools-common
)

case "$mode" in
  base)
    packages=("${base_packages[@]}")
    ;;
  mininet)
    packages=("${base_packages[@]}" "${mininet_packages[@]}")
    ;;
  docker)
    packages=("${base_packages[@]}" "${docker_packages[@]}")
    ;;
  advanced)
    packages=("${base_packages[@]}" "${advanced_packages[@]}")
    ;;
  all)
    packages=("${base_packages[@]}" "${mininet_packages[@]}" "${docker_packages[@]}" "${advanced_packages[@]}")
    ;;
  *)
    echo "Usage: $0 [base|mininet|docker|advanced|all]"
    exit 2
    ;;
esac

echo "Installing VM networking tools: ${mode}"
echo "This needs your Ubuntu sudo password."

echo "wireshark-common wireshark-common/install-setuid boolean true" | sudo debconf-set-selections || true
sudo apt update
sudo DEBIAN_FRONTEND=noninteractive apt install -y "${packages[@]}"

if getent group wireshark >/dev/null 2>&1; then
  sudo usermod -aG wireshark "$USER" || true
fi

if [[ "$mode" == "docker" || "$mode" == "all" ]]; then
  sudo usermod -aG docker "$USER" || true
  sudo systemctl enable --now docker || true
fi

if [[ "$mode" == "mininet" || "$mode" == "all" ]]; then
  sudo systemctl enable --now openvswitch-switch || true
fi

echo
echo "Install finished. Log out of the VM and reconnect if group membership changed."
echo "Then run: ./90_工具脚本/检查环境.sh"
