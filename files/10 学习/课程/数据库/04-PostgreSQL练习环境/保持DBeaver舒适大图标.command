#!/bin/zsh

set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="/Applications/DBeaver.app/Contents/Eclipse/configuration/org.eclipse.osgi"
BACKUP="$DIR/配置备份/DBeaver-大图标测试"

if [[ ! -d "$ROOT" ]]; then
  print -u2 "尚未找到 DBeaver 图标缓存；本次先正常启动，下一次启动时会自动放大。"
  exit 0
fi

mkdir -p "$BACKUP"
if [[ ! -f "$BACKUP/原始图标缓存.tar.gz" ]]; then
  find "$ROOT" -path '*/.cp/icons/*' -type f -print0 |
    tar --null -T - -czf "$BACKUP/原始图标缓存.tar.gz"
fi

# Always start from the original cache so repeated launches keep the same size.
tar -xzf "$BACKUP/原始图标缓存.tar.gz" -C /

find "$ROOT" -path '*/.cp/icons/*.svg' -type f -print0 |
  while IFS= read -r -d '' file; do
    perl -0pi -e 's{(<svg\b.*?>)}{my $x=$1; $x =~ s/width="16"/width="32"/; $x =~ s/height="16"/height="32"/; if ($x !~ /\bwidth=/ && $x =~ /viewBox="0 0 16 16"/) { $x =~ s/<svg/<svg width="32" height="32"/; } $x}se' "$file"
  done

find "$ROOT" -path '*/.cp/icons/*.png' -type f -print0 |
  while IFS= read -r -d '' file; do
    dimensions=$(sips -g pixelWidth -g pixelHeight "$file" 2>/dev/null |
      awk '/pixelWidth:/{w=$2}/pixelHeight:/{h=$2}END{print w "x" h}')
    case "$dimensions" in
      16x16) sips -z 32 32 "$file" >/dev/null ;;
      32x32) sips -z 64 64 "$file" >/dev/null ;;
    esac
  done

echo "DBeaver 舒适大图标配置已完成：16px 图标已放大为 32px。"
if pgrep -f '/Applications/DBeaver.app/Contents/MacOS/dbeaver' >/dev/null; then
  echo "DBeaver 当前正在运行；完全退出并重新打开后生效。"
fi
