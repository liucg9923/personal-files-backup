#!/bin/zsh

set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
MODEL="$DIR/ER关系图与建模/university-可编辑模型.dbm"

open -a '/Applications/pgModeler.app'
open -R "$MODEL"
