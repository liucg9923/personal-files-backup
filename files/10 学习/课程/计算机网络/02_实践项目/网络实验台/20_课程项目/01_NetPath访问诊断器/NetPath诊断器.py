#!/usr/bin/env python3

import sys
from urllib.parse import urlparse


def diagnose(url: str) -> None:
    """拆解并显示一个 HTTP/HTTPS URL。"""

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("目前只支持 http 和 https URL")

    if parsed.hostname is None:
        raise ValueError("URL 中没有有效的主机名")

    scheme = parsed.scheme
    host = parsed.hostname

    if parsed.port is not None:
        port = parsed.port
    elif scheme == "https":
        port = 443
    else:
        port = 80

    path = parsed.path or "/"

    if parsed.query:
        path += "?" + parsed.query

    print(f"协议类型: {scheme}")
    print(f"主机名:   {host}")
    print(f"端口号:   {port}")
    print(f"路径:     {path}")


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in ("diagnose", "诊断"):
        print("用法: python3 NetPath诊断器.py 诊断 <URL>")
        print("兼容旧命令: python3 NetPath诊断器.py diagnose <URL>")
        raise SystemExit(2)

    diagnose(sys.argv[2])


if __name__ == "__main__":
    main()
