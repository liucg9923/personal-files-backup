#!/usr/bin/env bash
set -euo pipefail

SYSTEM_NAME="$(uname -s)"
missing_required=0

show_command() {
  local cmd="$1"
  local resolved
  resolved="$(command -v "$cmd" 2>/dev/null || true)"
  if [[ -n "$resolved" ]]; then
    printf "ok       %-14s %s\n" "$cmd" "$resolved"
  else
    printf "missing  %-14s\n" "$cmd"
    return 1
  fi
}

echo "== System =="
uname -a
printf "shell: %s\n" "${SHELL:-unknown}"
printf "user: %s\n" "$(id -un 2>/dev/null || whoami)"
echo

common_required=(python3 git curl nc tcpdump ping)
if [[ "$SYSTEM_NAME" == "Darwin" ]]; then
  platform_required=(dig traceroute)
  core_useful=(nslookup iperf3 nmap socat mtr tshark dumpcap capinfos scapy)
  advanced_optional=(docker kubectl helm containerlab)
else
  platform_required=(ip ss dig traceroute)
  core_useful=(mtr tshark dumpcap socat openssl ethtool iperf3 iptables nft nmap scapy)
  advanced_optional=(conntrack bpftrace bpftool tcplife-bpfcc tcptop-bpfcc tcpretrans-bpfcc docker mn ovs-vsctl kubectl cilium hubble containerlab)
fi

echo "== Required tools =="
for cmd in "${common_required[@]}" "${platform_required[@]}"; do
  if ! show_command "$cmd"; then
    missing_required=1
  fi
done
echo

echo "== Core useful tools =="
for cmd in "${core_useful[@]}"; do
  show_command "$cmd" || true
done
echo

echo "== Advanced / situational tools =="
echo "Missing entries in this section are not setup failures."
for cmd in "${advanced_optional[@]}"; do
  show_command "$cmd" || true
done
echo

echo "== Network snapshot =="
if [[ "$SYSTEM_NAME" == "Darwin" ]]; then
  default_interface="$(route -n get default 2>/dev/null | awk '/interface:/{print $2; exit}')"
  default_gateway="$(route -n get default 2>/dev/null | awk '/gateway:/{print $2; exit}')"
  printf "default interface: %s\n" "${default_interface:-unknown}"
  printf "default gateway:   %s\n" "${default_gateway:-unknown}"
  if [[ "$default_interface" == utun* ]]; then
    echo "note: a VPN/TUN interface owns the default route; DNS and path results may be synthetic."
  fi
  if [[ -n "$default_interface" ]]; then
    ifconfig "$default_interface" 2>/dev/null | sed -n '1,14p' || true
  fi
  netstat -rn -f inet 2>/dev/null | sed -n '1,14p' || true
else
  ip -br address || true
  ip route || true
  ip neigh 2>/dev/null | sed -n '1,20p' || true
fi
echo

echo "== Python socket check =="
python3 - <<'PY'
import socket
from ipaddress import ip_address, ip_network

print("python host:", socket.gethostname())
print("localhost:", socket.gethostbyname("localhost"))
addresses = socket.getaddrinfo("example.com", 80, proto=socket.IPPROTO_TCP)
resolved = sorted({item[4][0] for item in addresses})
print("example.com:", ", ".join(resolved))
benchmark_net = ip_network("198.18.0.0/15")
if any(ip_address(value.removeprefix("::ffff:")) in benchmark_net for value in resolved):
    print("note: 198.18.0.0/15 is a benchmark/synthetic range; a proxy/TUN is intercepting DNS or traffic.")
PY
echo

echo "== Runtime services =="
if [[ "$SYSTEM_NAME" == "Darwin" ]]; then
  if command -v colima >/dev/null 2>&1 && colima status >/dev/null 2>&1; then
    echo "Colima: running"
    docker version --format 'Docker: client {{.Client.Version}}, server {{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null || true
  else
    echo "Colima: stopped (start on demand with: netlab docker-start)"
  fi
else
  printf "Docker service: %s\n" "$(systemctl is-active docker 2>/dev/null || echo unavailable)"
  printf "Open vSwitch:  %s\n" "$(systemctl is-active openvswitch-switch 2>/dev/null || echo unavailable)"
  printf "GNS3 compute:  %s\n" "$(systemctl --user is-active gns3-compute.service 2>/dev/null || echo unavailable)"
fi
echo

if [[ "$SYSTEM_NAME" == "Darwin" ]]; then
  echo "== Ubuntu VM core check =="
  if ssh -o BatchMode=yes -o ConnectTimeout=5 vm '
    printf "host: "; hostname
    . /etc/os-release
    printf "os: %s\n" "$PRETTY_NAME"
    printf "arch: "; uname -m
    for cmd in ip ss tcpdump curl dig tshark ethtool iperf3 nft bpftrace bpftool docker mn ovs-vsctl scapy; do
      if command -v "$cmd" >/dev/null 2>&1; then
        printf "ok       %-14s %s\n" "$cmd" "$(command -v "$cmd")"
      else
        printf "missing  %-14s\n" "$cmd"
      fi
    done
  '; then
    true
  else
    echo "VM unavailable. Start UTM Linux, then retry: netlab check"
  fi
  echo
fi

if [[ "$missing_required" -ne 0 ]]; then
  echo "Required tools are missing."
  if [[ "$SYSTEM_NAME" == "Darwin" ]]; then
    echo "Run: ./90_工具脚本/安装Mac工具.sh base"
  else
    echo "Run: ./90_工具脚本/安装VM工具.sh base"
  fi
  exit 1
fi

echo "Environment check: PASS"
