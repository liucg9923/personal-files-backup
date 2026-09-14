#!/usr/bin/env bash
set -euo pipefail

action="${1:-up}"

cleanup() {
  sudo ip netns del h1 2>/dev/null || true
  sudo ip netns del h2 2>/dev/null || true
  sudo ip netns del r1 2>/dev/null || true
}

if [[ "$action" == "cleanup" ]]; then
  cleanup
  echo "cleaned namespaces: h1 h2 r1"
  exit 0
fi

cleanup

sudo ip netns add h1
sudo ip netns add h2
sudo ip netns add r1

sudo ip link add veth-h1 type veth peer name veth-r1a
sudo ip link add veth-h2 type veth peer name veth-r1b

sudo ip link set veth-h1 netns h1
sudo ip link set veth-r1a netns r1
sudo ip link set veth-h2 netns h2
sudo ip link set veth-r1b netns r1

sudo ip -n h1 addr add 10.0.1.1/24 dev veth-h1
sudo ip -n r1 addr add 10.0.1.254/24 dev veth-r1a
sudo ip -n h2 addr add 10.0.2.1/24 dev veth-h2
sudo ip -n r1 addr add 10.0.2.254/24 dev veth-r1b

for ns in h1 h2 r1; do
  sudo ip -n "$ns" link set lo up
done
sudo ip -n h1 link set veth-h1 up
sudo ip -n h2 link set veth-h2 up
sudo ip -n r1 link set veth-r1a up
sudo ip -n r1 link set veth-r1b up

sudo ip -n h1 route add default via 10.0.1.254
sudo ip -n h2 route add default via 10.0.2.254
sudo ip netns exec r1 sysctl -w net.ipv4.ip_forward=1 >/dev/null

echo "== topology =="
echo "h1 10.0.1.1/24 --- 10.0.1.254 r1 10.0.2.254 --- 10.0.2.1/24 h2"
echo
echo "== routes =="
sudo ip -n h1 route
sudo ip -n r1 route
sudo ip -n h2 route
echo
echo "== ping h1 -> h2 =="
sudo ip netns exec h1 ping -c 3 10.0.2.1
echo
echo "Try captures:"
echo "  sudo ip netns exec r1 tcpdump -i veth-r1a -nn icmp"
echo "  sudo ip netns exec h1 ping 10.0.2.1"
echo
echo "Cleanup:"
echo "  ./双主机路由器.sh cleanup"
