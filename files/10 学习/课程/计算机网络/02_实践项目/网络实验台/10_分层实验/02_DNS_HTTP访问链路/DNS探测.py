#!/usr/bin/env python3
import argparse
import socket


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve a host with getaddrinfo.")
    parser.add_argument("host", nargs="?", default="example.com")
    parser.add_argument("--port", type=int, default=80)
    args = parser.parse_args()

    print(f"Resolving {args.host}:{args.port}")
    answers = socket.getaddrinfo(args.host, args.port, proto=socket.IPPROTO_TCP)
    seen = set()
    for family, socktype, proto, canonname, sockaddr in answers:
        key = (family, sockaddr)
        if key in seen:
            continue
        seen.add(key)
        family_name = "IPv6" if family == socket.AF_INET6 else "IPv4"
        print(f"{family_name:4} {sockaddr}")


if __name__ == "__main__":
    main()

