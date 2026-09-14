#!/usr/bin/env python3
import argparse
import socket
from datetime import datetime


def log(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Minimal TCP echo server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--max-clients", type=int, default=1)
    args = parser.parse_args()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((args.host, args.port))
        server.listen()
        log(f"listening on tcp://{args.host}:{args.port}")

        for client_no in range(1, args.max_clients + 1):
            conn, addr = server.accept()
            with conn:
                log(f"accepted client {client_no} from {addr[0]}:{addr[1]}")
                data = conn.recv(4096)
                log(f"received {len(data)} bytes: {data!r}")
                reply = b"echo:" + data
                conn.sendall(reply)
                log(f"sent {len(reply)} bytes: {reply!r}")

        log("server done")


if __name__ == "__main__":
    main()

