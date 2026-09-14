#!/usr/bin/env python3
"""在封闭的 GNS3 实验网中构造并发送少量自定义数据包。"""

from __future__ import annotations

import argparse
import ipaddress
import socket
import sys

from scapy.all import (
    ARP,
    Ether,
    ICMP,
    IP,
    Raw,
    TCP,
    UDP,
    conf,
    get_if_addr,
    get_if_hwaddr,
    hexdump,
    sendp,
    srp1,
)


LAB_DEFAULT_TARGET = "10.20.0.2"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="用 Scapy 代替 ping，在 GNS3 私有实验网中构造 Ethernet/IP 数据包。"
    )
    parser.add_argument("类型", choices=("udp", "icmp", "tcp-syn", "arp"))
    parser.add_argument("--目标", default=LAB_DEFAULT_TARGET, help="目标 IPv4 地址")
    parser.add_argument("--内容", default="你好，这是我用 Scapy 构造的数据。", help="UDP/TCP 负载")
    parser.add_argument("--次数", type=int, default=1, help="发送次数，范围 1-20")
    parser.add_argument("--间隔", type=float, default=0.5, help="多个包之间的秒数")
    parser.add_argument("--源端口", type=int, default=40000)
    parser.add_argument("--目标端口", type=int, default=9000)
    parser.add_argument("--网卡", default="eth0")
    parser.add_argument("--等待回包", type=float, default=2.0, help="ARP/UDP 回包等待秒数")
    return parser.parse_args()


def validate(args: argparse.Namespace) -> ipaddress.IPv4Address:
    try:
        target = ipaddress.ip_address(args.目标)
    except ValueError as exc:
        raise SystemExit(f"目标地址无效：{exc}") from exc

    if not isinstance(target, ipaddress.IPv4Address):
        raise SystemExit("本实验脚本当前只处理 IPv4。")
    if not (target.is_private or target.is_loopback or target.is_link_local):
        raise SystemExit("安全限制：只能向私有、回环或链路本地地址发包。")
    if not 1 <= args.次数 <= 20:
        raise SystemExit("安全限制：--次数 必须在 1 到 20 之间。")
    if args.间隔 < 0.05:
        raise SystemExit("安全限制：--间隔 不能小于 0.05 秒。")
    for label, port in (("源端口", args.源端口), ("目标端口", args.目标端口)):
        if not 1 <= port <= 65535:
            raise SystemExit(f"{label}必须在 1 到 65535 之间。")
    return target


def resolve_mac(iface: str, target: str, timeout: float) -> str:
    request = Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=target)
    answer = srp1(request, iface=iface, timeout=timeout, verbose=False)
    if answer is None or not answer.haslayer(ARP):
        raise SystemExit(f"没有收到 {target} 的 ARP 应答，请检查两端网卡、IP 和 GNS3 链路。")
    return str(answer[ARP].hwsrc)


def show_packet(packet) -> None:
    print("\n即将发送的分层结构：")
    packet.show()
    print("原始字节（十六进制）：")
    hexdump(packet)


def main() -> int:
    args = parse_args()
    target = validate(args)
    conf.verb = 0

    iface = args.网卡
    source_ip = get_if_addr(iface)
    source_mac = get_if_hwaddr(iface)

    print(f"网卡：{iface}")
    print(f"源地址：{source_ip} / {source_mac}")
    print(f"目标地址：{target}")

    if args.类型 == "arp":
        packet = Ether(src=source_mac, dst="ff:ff:ff:ff:ff:ff") / ARP(
            op="who-has", psrc=source_ip, pdst=str(target)
        )
        show_packet(packet)
        answer = srp1(packet, iface=iface, timeout=args.等待回包, verbose=False)
        if answer is None:
            print("结果：没有收到 ARP 应答。")
            return 1
        print(f"结果：{answer[ARP].psrc} 的 MAC 是 {answer[ARP].hwsrc}")
        return 0

    target_mac = resolve_mac(iface, str(target), args.等待回包)
    ethernet = Ether(src=source_mac, dst=target_mac)
    ipv4 = IP(src=source_ip, dst=str(target))
    payload = Raw(load=args.内容.encode("utf-8"))

    udp_socket = None
    if args.类型 == "udp":
        udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        udp_socket.bind((source_ip, args.源端口))
        packet = ethernet / ipv4 / UDP(sport=args.源端口, dport=args.目标端口) / payload
    elif args.类型 == "icmp":
        packet = ethernet / ipv4 / ICMP(type="echo-request") / payload
    else:
        packet = ethernet / ipv4 / TCP(
            sport=args.源端口, dport=args.目标端口, flags="S", seq=1000
        ) / payload

    show_packet(packet)
    sendp(packet, iface=iface, count=args.次数, inter=args.间隔, verbose=False)
    print(f"结果：已发送 {args.次数} 个 {args.类型} 包。")
    if udp_socket is not None:
        udp_socket.settimeout(args.等待回包)
        try:
            data, address = udp_socket.recvfrom(65535)
            print(f"回包：来自 {address[0]}:{address[1]}，内容={data.decode('utf-8', errors='replace')}")
        except TimeoutError:
            print("回包：等待超时。接收端可能未运行，或目标端口不匹配。")
        finally:
            udp_socket.close()
    print("观察提示：在 GNS3 链路上开始抓包，过滤 ip.addr == " + str(target))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PermissionError:
        print("需要原始套接字权限；请在 GNS3 的 Scapy 容器中运行。", file=sys.stderr)
        raise SystemExit(2)
