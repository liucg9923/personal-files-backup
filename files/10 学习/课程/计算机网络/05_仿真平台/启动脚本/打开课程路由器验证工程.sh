#!/usr/bin/env bash
set -euo pipefail

START_SERVER="/Users/liucg/Downloads/计算机网络/05_仿真平台/启动脚本/启动GNS3本地服务.sh"

"$START_SERVER"
open -a /Applications/GNS3.app

cat <<'EOF'
GNS3 已打开。
如果当前不是“00_FRR路由器_安装验证”工程：
1. 点击顶部“Open project”文件夹按钮。
2. 点击“Recent projects...”并选择“00_FRR路由器_安装验证”。
3. 如果最近项目中没有它，切换到“Projects library”后选择该工程并点击“OK”。
EOF
