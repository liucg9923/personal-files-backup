#!/usr/bin/env python3
import json,subprocess
from pathlib import Path
p=Path.home()/'我的文件/90 文件管理/恢复与备份'
for name in ['GitHub备份状态.json','快照状态.json','最近运行.json','iCloud上传验收.json']:
 q=p/name
 print('\n'+name)
 print(q.read_text() if q.exists() else '尚未生成')
tool=Path.home()/'Library/Application Support/PersonalFileBackup/icloud-status'
if tool.exists():
 r=subprocess.run([str(tool)],capture_output=True,text=True)
 if r.returncode==0:
  result=json.loads(r.stdout);(p/'iCloud上传验收.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
  print('\niCloud 当前上传状态\n'+r.stdout)
