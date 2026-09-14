#!/usr/bin/env python3
import argparse
import socket
from datetime import datetime


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Minimal UDP echo client.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9001)
    parser.add_argument("--message", default="hello udp")
    args = parser.parse_args()

    payload = args.message.encode()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(5)
        sock.sendto(payload, (args.host, args.port))
        local_ip, local_port = sock.getsockname()
        log(f"local endpoint is {local_ip}:{local_port}")
        log(f"sent {len(payload)} bytes to udp://{args.host}:{args.port}: {payload!r}")
        reply, addr = sock.recvfrom(4096)
        log(f"received {len(reply)} bytes from {addr[0]}:{addr[1]}: {reply!r}")


if __name__ == "__main__":
    main()

