#!/usr/bin/env python3
"""按迁移记录逆序回退，只回退位置，不覆盖任何现有文件。默认预览。"""
import argparse,json,os,subprocess
from pathlib import Path
root=Path.home()/'我的文件'; audit=root/'90 文件管理/迁移记录/2026-09-14'
a=argparse.ArgumentParser();a.add_argument('--apply',action='store_true');args=a.parse_args()
rows=json.loads((audit/'移动记录.json').read_text())
for x in reversed(rows):
 s=Path(x['source']);d=Path(x['destination'])
 print(str(d)+' -> '+str(s))
 if not args.apply:continue
 if not d.exists():raise RuntimeError('待恢复来源不存在: '+str(d))
 if not s.is_symlink() or s.resolve()!=d.resolve():raise RuntimeError('原位置不再是本次兼容链接，停止以免覆盖: '+str(s))
 s.unlink();d.rename(s);subprocess.run(['/usr/bin/chflags','nohidden',str(s)],check=True)
if args.apply:
 for x in json.loads((audit/'隐藏项目.json').read_text()):
  p=Path(x['path'])
  if p.exists() or p.is_symlink():subprocess.run(['/usr/bin/chflags','-h','nohidden',str(p)],check=True)
 print('原文件位置已恢复。新建的中文导航保留，可单独检查后移除。')
