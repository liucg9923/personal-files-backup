#!/usr/bin/env python3
import argparse
import socket
from datetime import datetime


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Minimal TCP echo client.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--message", default="hello tcp")
    args = parser.parse_args()

    payload = args.message.encode()
    log(f"connecting to tcp://{args.host}:{args.port}")
    with socket.create_connection((args.host, args.port), timeout=5) as sock:
        local_ip, local_port = sock.getsockname()
        log(f"local endpoint is {local_ip}:{local_port}")
        sock.sendall(payload)
        log(f"sent {len(payload)} bytes: {payload!r}")
        reply = sock.recv(4096)
        log(f"received {len(reply)} bytes: {reply!r}")


if __name__ == "__main__":
    main()

