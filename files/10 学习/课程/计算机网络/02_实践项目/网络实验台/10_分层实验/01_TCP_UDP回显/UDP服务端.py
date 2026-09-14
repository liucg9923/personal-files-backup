#!/usr/bin/env python3
import argparse
import socket
from datetime import datetime


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Minimal UDP echo server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9001)
    parser.add_argument("--max-messages", type=int, default=1)
    args = parser.parse_args()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        server.bind((args.host, args.port))
        log(f"listening on udp://{args.host}:{args.port}")

        for index in range(1, args.max_messages + 1):
            data, addr = server.recvfrom(4096)
            log(f"received datagram {index} from {addr[0]}:{addr[1]}: {data!r}")
            reply = b"echo:" + data
            server.sendto(reply, addr)
            log(f"sent {len(reply)} bytes back to {addr[0]}:{addr[1]}")

        log("server done")


if __name__ == "__main__":
    main()

