#!/usr/bin/env python3
"""显示 Scapy 收到的包，并对实验 UDP 数据发送一个自定义 ACK。"""

from __future__ import annotations

import argparse
import socket
from datetime import datetime

from scapy.all import Ether, IP, Raw, UDP, hexdump, sendp, sniff


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scapy 实验接收端")
    parser.add_argument("--网卡", default="eth0")
    parser.add_argument("--端口", type=int, default=9000)
    parser.add_argument("--不回包", action="store_true", help="只观察，不发送 UDP ACK")
    return parser.parse_args()


def readable_payload(packet) -> str:
    if not packet.haslayer(Raw):
        return "<无应用层负载>"
    raw = bytes(packet[Raw].load)
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.hex(" ")


def main() -> None:
    args = parse_args()
    udp_guard = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp_guard.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    udp_guard.bind(("0.0.0.0", args.端口))
    print(f"Scapy 接收端已启动：网卡={args.网卡}，实验 UDP 端口={args.端口}", flush=True)
    print("按 Ctrl+C 停止。", flush=True)

    def handle(packet) -> None:
        now = datetime.now().strftime("%H:%M:%S")
        print(f"\n[{now}] {packet.summary()}", flush=True)
        print(f"负载：{readable_payload(packet)}", flush=True)
        hexdump(packet)

        if (
            not args.不回包
            and packet.haslayer(Ether)
            and packet.haslayer(IP)
            and packet.haslayer(UDP)
            and int(packet[UDP].dport) == args.端口
        ):
            reply = (
                Ether(src=packet[Ether].dst, dst=packet[Ether].src)
                / IP(src=packet[IP].dst, dst=packet[IP].src)
                / UDP(sport=args.端口, dport=packet[UDP].sport)
                / Raw(load=("ACK：已收到「" + readable_payload(packet) + "」").encode("utf-8"))
            )
            sendp(reply, iface=args.网卡, verbose=False)
            print("已发送自定义 UDP ACK。", flush=True)

    sniff(iface=args.网卡, filter="ip", prn=handle, store=False)


if __name__ == "__main__":
    main()
