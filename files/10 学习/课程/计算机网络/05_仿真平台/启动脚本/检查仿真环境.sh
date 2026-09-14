#!/usr/bin/env bash
set -euo pipefail

echo "== Mac =="
uname -m
sw_vers | sed -n '1,3p'

echo
echo "== Wireshark =="
/Applications/Wireshark.app/Contents/MacOS/tshark --version | sed -n '1,4p'
/Applications/Wireshark.app/Contents/MacOS/dumpcap -D | sed -n '1,12p'

echo
echo "== GNS3 =="
/Users/liucg/GNS3-NetLab/venv-gns3-server/bin/gns3server --version
test -x /Applications/GNS3.app/Contents/MacOS/gns3 && echo "GNS3 GUI: OK"

UBRIDGE="/Applications/GNS3.app/Contents/MacOS/ubridge"
SERVER_CONFIG="/Users/liucg/GNS3-NetLab/gns3_server.conf"
TELNET_PROXY="/Users/liucg/GNS3-NetLab/venv-gns3-server/lib/python3.12/site-packages/gns3server/utils/asyncio/telnet_server.py"
FRR_IMAGE="/Users/liucg/GNS3-NetLab/workspace/images/QEMU/frr-8.2.2.qcow2"
test -x "$UBRIDGE" && "$UBRIDGE" -v

CONFIGURED_UBRIDGE="$(awk -F ' = ' '/^ubridge_path = /{print $2}' "$SERVER_CONFIG")"
if [ "$CONFIGURED_UBRIDGE" = "$UBRIDGE" ]; then
  echo "uBridge server path: OK"
else
  echo "uBridge server path: MISSING OR INCORRECT"
  exit 1
fi

if rg -q 'hasattr\(socket, "TCP_KEEPALIVE"\)' "$TELNET_PROXY"; then
  echo "GNS3 macOS console proxy: OK"
else
  echo "GNS3 macOS console proxy: MISSING COMPATIBILITY FIX"
  exit 1
fi

if curl --noproxy '*' -fsS http://127.0.0.1:3080/v3/version >/dev/null 2>&1; then
  echo "GNS3 local service: OK (127.0.0.1:3080)"
else
  echo "GNS3 local service: not running"
fi

if [ -f "$FRR_IMAGE" ] \
  && [ "$(stat -f '%z' "$FRR_IMAGE")" = "56609280" ] \
  && [ "$(md5 -q "$FRR_IMAGE")" = "45cda6b991a1b9e8205a3a0ecc953640" ]; then
  echo "FRR 8.2.2 router image: OK"
else
  echo "FRR 8.2.2 router image: MISSING OR FAILED CHECKSUM"
  exit 1
fi

echo
echo "== Local node tools =="
/opt/homebrew/bin/vpcs -v 2>&1 | sed -n '1,4p'
/opt/homebrew/bin/dynamips 2>&1 | sed -n '1,5p' || true
/opt/homebrew/bin/qemu-system-aarch64 --version 2>/dev/null | sed -n '1,3p' || true
/opt/homebrew/bin/qemu-system-x86_64 --version 2>/dev/null | sed -n '1,3p' || true

echo
echo "== Ubuntu VM =="
ssh -o BatchMode=yes -o ConnectTimeout=5 vm 'uname -m; command -v tshark; command -v tcpdump; command -v docker; command -v mn' 2>/dev/null || {
  echo "VM check skipped or ssh vm unavailable."
}
