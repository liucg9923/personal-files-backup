#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "请使用 sudo 运行此脚本。" >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y \
  build-essential flex bison \
  clang llvm lld \
  cmake ninja-build pkg-config \
  git gdb valgrind \
  python3 python3-venv python3-pip \
  openjdk-17-jdk-headless antlr4 \
  spim graphviz \
  zip unzip curl ca-certificates
apt-get clean

echo
echo "编译原理实验工具安装完成。"
