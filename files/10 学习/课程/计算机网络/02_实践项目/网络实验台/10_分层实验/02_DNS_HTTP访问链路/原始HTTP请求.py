#!/usr/bin/env python3
import argparse
import socket
import ssl


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a raw HTTP/HTTPS GET request.")
    parser.add_argument("host", nargs="?", default="example.com")
    parser.add_argument("path", nargs="?", default="/")
    parser.add_argument("--https", action="store_true")
    parser.add_argument("--bytes", type=int, default=1200)
    args = parser.parse_args()

    port = 443 if args.https else 80
    request = (
        f"GET {args.path} HTTP/1.1\r\n"
        f"Host: {args.host}\r\n"
        "User-Agent: network-lab/0.1\r\n"
        "Connection: close\r\n"
        "\r\n"
    ).encode()

    raw = socket.create_connection((args.host, port), timeout=10)
    with raw:
        if args.https:
            context = ssl.create_default_context()
            sock = context.wrap_socket(raw, server_hostname=args.host)
        else:
            sock = raw

        with sock:
            print(f"connected: local={sock.getsockname()} remote={sock.getpeername()}")
            print("--- request ---")
            print(request.decode(), end="")
            sock.sendall(request)
            response = sock.recv(args.bytes)
            print("--- first response bytes ---")
            print(response.decode("utf-8", errors="replace"))


if __name__ == "__main__":
    main()

