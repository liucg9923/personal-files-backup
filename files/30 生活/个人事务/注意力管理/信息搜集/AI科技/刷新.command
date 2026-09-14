#!/bin/zsh
set -eu

task_root="${0:A:h}"
/usr/bin/python3 "$task_root/scripts/collect.py" --open
