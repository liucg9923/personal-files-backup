#!/usr/bin/env python3
"""一次性、可恢复的方案二迁移。旧路径保留隐藏兼容链接。"""
import os, json, subprocess, stat, time
from pathlib import Path

H=Path('/Users/liucg'); ROOT=H/'我的文件'; AUDIT=ROOT/'90 文件管理/迁移记录/2026-09-14'
MOVES=[
('Downloads/编译原理','10 学习/课程/编译原理'),
('Downloads/数据库','10 学习/课程/数据库'),
('Downloads/计算机网络','10 学习/课程/计算机网络'),
('Downloads/线性代数','10 学习/课程/线性代数'),
('Downloads/个人/软件工程','10 学习/课程/软件工程'),
('Downloads/个人/微机接口','10 学习/课程/微机接口'),
('Downloads/个人/Falshing English','10 学习/英语'),
('Downloads/个人/建模竞赛','10 学习/竞赛/数学建模'),
('Downloads/个人/我的课表.xlsx','10 学习/学业安排/我的课表.xlsx'),
('Downloads/个人/科研相关/保研信息分析','20 科研/升学与科研规划/保研信息分析'),
('Downloads/个人/科研相关/1.8 科研训练','20 科研/研究项目/医学图像分割训练'),
('Downloads/个人/科研相关/书籍','20 科研/论文与参考资料/科研书籍'),
('dev/ppi-ddg-research','20 科研/研究项目/蛋白质相互作用研究'),
('molecularGNN_smiles','20 科研/研究项目/分子图神经网络'),
('plant_disease','20 科研/研究项目/植物病害识别'),
('Downloads/个人/书籍','30 生活/阅读资料'),
('Downloads/个人/注意力管理','30 生活/个人事务/注意力管理'),
('租房协议.docx','30 生活/重要文档/租房协议.docx'),
('yijing.py','30 生活/个人工具/易经记录/yijing.py'),
('yijing_history.jsonl','30 生活/个人工具/易经记录/yijing_history.jsonl'),
('Downloads/个人/杂项事务/旧事/经济关注','30 生活/重要文档/经济关注材料'),
('Downloads/个人/杂项事务/旧事/壁纸','40 笔记与媒体入口/壁纸'),
('Downloads/个人/杂项事务/旧事','80 归档/往年资料'),
('Downloads/个人/杂项事务/吉林大学2024级计科培养方案核查_2026-09-14','10 学习/学业安排/吉林大学2024级计科培养方案核查_2026-09-14'),
('Downloads/个人/杂项事务/我的课表 (1).xlsx','10 学习/学业安排/我的课表-另存版本.xlsx'),
('Downloads/个人/杂项事务/bilibili-study-mode','30 生活/个人工具/B站学习模式'),
('Downloads/个人/杂项事务/GitHub历史归档-20260908-012531','80 归档/整理与修复记录/GitHub历史归档-20260908-012531'),
('Downloads/个人/杂项事务/GitHub仓库整理-20260908-011056','80 归档/整理与修复记录/GitHub仓库整理-20260908-011056'),
('Downloads/个人/杂项事务/Obsidian检查修复-20260908-010433','80 归档/整理与修复记录/Obsidian检查修复-20260908-010433'),
('Downloads/个人/杂项事务/quiet-inbox','80 归档/已停用工具/quiet-inbox'),
('Documents/Obsidian configuration backups','80 归档/笔记备份/配置备份'),
('Documents/Obsidian重构备份','80 归档/笔记备份/重构备份'),
('Documents/show me the money','80 归档/旧项目/show me the money'),
('Downloads/CUMCM 1.2.1-20260904165823.exe','80 归档/安装包/CUMCM 1.2.1-20260904165823.exe'),
]
for n in ['downloadsuni.sqlite3','practice','practice.db','school.db','uni.sql','uni.sqlite','university_7e.sqlite3']:
 MOVES.append((n,'10 学习/课程/数据库/03-当前练习与个人资料/主目录实验文件/'+n))

def signature(p):
 if p.is_symlink():return {'kind':'link','target':os.readlink(p)}
 s=p.stat();return {'kind':'dir' if p.is_dir() else 'file','device':s.st_dev,'inode':s.st_ino,'size':s.st_size,'mtime_ns':s.st_mtime_ns}
def hidden(p):
 subprocess.run(['/usr/bin/chflags','-h','hidden',str(p)],check=True)
def main():
 AUDIT.mkdir(parents=True,exist_ok=True)
 record=AUDIT/'移动记录.json'
 log=json.loads(record.read_text()) if record.exists() else []
 (AUDIT/'计划.json').write_text(json.dumps(MOVES,ensure_ascii=False,indent=2))
 for src,rel in MOVES:
  s=H/src;d=ROOT/rel
  if s.is_symlink() and s.resolve()==d.resolve() and d.exists():continue
  if not s.exists():raise RuntimeError('来源缺失: '+str(s))
  if d.exists() or d.is_symlink():raise RuntimeError('拒绝覆盖: '+str(d))
  before=signature(s);d.parent.mkdir(parents=True,exist_ok=True)
  s.rename(d)
  after=signature(d)
  if before!=after:raise RuntimeError('移动前后对象不一致: '+str(d))
  s.symlink_to(d,target_is_directory=d.is_dir());hidden(s)
  entry={'source':str(s),'destination':str(d),'before':before,'after':after,'compatibility_link':True,'time':time.strftime('%Y-%m-%dT%H:%M:%S%z')}
  log.append(entry);record.write_text(json.dumps(log,ensure_ascii=False,indent=2))
  print('已归位:',rel,flush=True)
 # 残留混合资料保留完整上下文，明确为待归类而非当前任务。
 s=H/'Downloads/个人/杂项事务';d=ROOT/'80 归档/待归类旧资料'
 if not s.is_symlink():
  d.parent.mkdir(parents=True,exist_ok=True);before=signature(s);s.rename(d);s.symlink_to(d,target_is_directory=True);hidden(s)
  log.append({'source':str(s),'destination':str(d),'before':before,'after':signature(d),'compatibility_link':True})
  record.write_text(json.dumps(log,ensure_ascii=False,indent=2))
 # 剩余个人目录只承载同步空间和旧路径兼容入口。
 hidden(H/'Downloads/个人')
 aliases={
 '00 收件箱':H/'Downloads',
 '40 笔记与媒体入口/我的笔记（庚）':H/'Documents/庚',
 '40 笔记与媒体入口/照片图库':H/'Pictures',
 '40 笔记与媒体入口/视频':H/'Movies',
 '40 笔记与媒体入口/音乐':H/'Music',
 '40 笔记与媒体入口/同步空间':H/'Downloads/个人/同步空间',
 '40 笔记与媒体入口/iCloud 云盘':H/'Library/Mobile Documents/com~apple~CloudDocs',
 '20 科研/论文与参考资料/Zotero 文献库':H/'Zotero',
 '30 生活/阅读资料/Calibre 电子书库':H/'calibre 書庫',
 '90 文件管理/软件数据与原始位置/GNS3 网络实验环境':H/'GNS3-NetLab',
 '90 文件管理/软件数据与原始位置/Python 科研环境（cpi）':H/'cpi',
 '90 文件管理/软件数据与原始位置/Packet Tracer 模拟器数据':H/'Cisco Packet Tracer 9.0.1',
 '90 文件管理/软件数据与原始位置/Codex 历史工作目录':H/'Documents/Codex',
 '90 文件管理/软件数据与原始位置/腾讯会议文件':H/'Documents/TencentMeeting',
 '90 文件管理/软件数据与原始位置/播放器日志':H/'Documents/com.quark.desktop.helper.player',
 '90 文件管理/软件数据与原始位置/音频增强许可数据':H/'Documents/alivc_license_dialogu_enhance_Default',
 '90 文件管理/软件数据与原始位置/环绕声许可数据':H/'Documents/alivc_license_surround_Default',
 '90 文件管理/软件数据与原始位置/软件数据（utmc）':H/'Documents/utmc_store.sqlite',
 }
 for rel,target in aliases.items():
  p=ROOT/rel;p.parent.mkdir(parents=True,exist_ok=True)
  if not p.exists() and not p.is_symlink():p.symlink_to(target,target_is_directory=target.is_dir())
 for s in ['cpi','GNS3-NetLab','Cisco Packet Tracer 9.0.1','Zotero','calibre 書庫','dev','dosbox','Documents/Codex','Documents/TencentMeeting','Documents/com.quark.desktop.helper.player','Documents/alivc_license_dialogu_enhance_Default','Documents/alivc_license_surround_Default','Documents/utmc_store.sqlite']:
  p=H/s
  if p.exists() or p.is_symlink():
   (AUDIT/'隐藏项目.json').write_text(json.dumps([{'path':str(H/x)} for x in ['Downloads/个人']+[z for z in ['cpi','GNS3-NetLab','Cisco Packet Tracer 9.0.1','Zotero','calibre 書庫','dev','dosbox','Documents/Codex','Documents/TencentMeeting','Documents/com.quark.desktop.helper.player','Documents/alivc_license_dialogu_enhance_Default','Documents/alivc_license_surround_Default','Documents/utmc_store.sqlite']]],ensure_ascii=False,indent=2))
   hidden(p)
 p=H/'Documents/我的文件'
 if not p.exists():p.symlink_to(ROOT,target_is_directory=True)
 (AUDIT/'中文入口.json').write_text(json.dumps({str(ROOT/k):str(v) for k,v in aliases.items()},ensure_ascii=False,indent=2))
 print('迁移完成，共',len(log),'项。')
if __name__=='__main__':main()
