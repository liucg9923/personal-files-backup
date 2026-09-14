#!/usr/bin/env bash
set -euo pipefail

mode="${1:-base}"

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is required. Install Homebrew first: https://brew.sh/"
  exit 1
fi

case "$mode" in
  base)
    brew install iperf3 nmap bind socat mtr netcat
    ;;
  wireshark)
    echo "Installing Wireshark GUI. macOS will ask for your administrator password."
    brew install --cask wireshark-app
    ;;
  all)
    brew install iperf3 nmap bind socat mtr netcat
    echo "Installing Wireshark GUI. macOS will ask for your administrator password."
    brew install --cask wireshark-app
    ;;
  *)
    echo "Usage: $0 [base|wireshark|all]"
    exit 2
    ;;
esac

echo "Done. Run ./90_工具脚本/检查环境.sh to verify."
