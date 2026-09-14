#!/usr/bin/env bash
set -euo pipefail

OUT_DIR="/Users/liucg/Downloads/计算机网络/05_仿真平台/Wireshark抓包样例"
TS="$(date +%Y%m%d-%H%M%S)"
OUT="$OUT_DIR/loopback-icmp-$TS.pcapng"
DUMPCAP="/Applications/Wireshark.app/Contents/MacOS/dumpcap"

mkdir -p "$OUT_DIR"

"$DUMPCAP" -i lo0 -a duration:4 -w "$OUT" >/tmp/netlab-dumpcap.out 2>/tmp/netlab-dumpcap.err &
CAP_PID="$!"

sleep 1
ping -c 3 127.0.0.1 >/dev/null
wait "$CAP_PID"

echo "抓包样例已生成：$OUT"
open -a /Applications/Wireshark.app "$OUT"
