#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/../10_分层实验/01_TCP_UDP回显"

tcp_pid=""
udp_pid=""

cleanup() {
  local server_pid
  for server_pid in "$tcp_pid" "$udp_pid"; do
    if [[ -n "$server_pid" ]] && kill -0 "$server_pid" 2>/dev/null; then
      kill "$server_pid" 2>/dev/null || true
    fi
  done
}
trap cleanup EXIT

echo "== TCP echo demo =="
python3 TCP服务端.py --host 127.0.0.1 --port 9000 --max-clients 1 > /tmp/network-lab-tcp-server.log 2>&1 &
tcp_pid=$!
sleep 0.5
python3 TCP客户端.py --host 127.0.0.1 --port 9000 --message "hello tcp from network-lab"
wait "$tcp_pid"
echo "-- TCP server log --"
cat /tmp/network-lab-tcp-server.log
echo

echo "== UDP echo demo =="
python3 UDP服务端.py --host 127.0.0.1 --port 9001 --max-messages 1 > /tmp/network-lab-udp-server.log 2>&1 &
udp_pid=$!
sleep 0.5
python3 UDP客户端.py --host 127.0.0.1 --port 9001 --message "hello udp from network-lab"
wait "$udp_pid"
echo "-- UDP server log --"
cat /tmp/network-lab-udp-server.log
echo

echo "Lab 01 passed. Next: open 10_分层实验/01_TCP_UDP回显/实验说明.md and repeat with tcpdump."
