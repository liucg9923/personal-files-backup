#!/usr/bin/env bash
set -euo pipefail

action="${1:-up}"
network="netlab_bridge"
web="netlab_web"

cleanup() {
  docker rm -f "$web" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
}

if [[ "$action" == "cleanup" ]]; then
  cleanup
  echo "cleaned docker network and container"
  exit 0
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon is not running. On this Mac, try: colima start"
  exit 1
fi

cleanup

docker network create "$network" >/dev/null
docker run -d --name "$web" --network "$network" -p 8080:80 nginx:alpine >/dev/null

echo "== Docker network =="
docker network inspect "$network" --format '{{json .IPAM.Config}}'
echo

echo "== Container addresses =="
docker inspect "$web" --format 'name={{.Name}} ip={{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}} ports={{json .NetworkSettings.Ports}}'
echo

echo "== Name-based access from another container =="
docker run --rm --network "$network" busybox wget -qO- "http://${web}" | sed -n '1,6p'
echo

echo "== Host port mapping =="
curl -I http://127.0.0.1:8080/ | sed -n '1,8p'
echo

echo "Try:"
echo "  docker exec -it ${web} sh"
echo "  docker network inspect ${network}"
echo "Cleanup:"
echo "  ./Docker网桥演示.sh cleanup"
