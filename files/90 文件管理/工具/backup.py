#!/usr/bin/env python3
"""个人资料备份：私有 Git 快照 + restic 本地快照 + iCloud 只增不删副本。"""
import argparse, datetime, fcntl, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, time
from pathlib import Path

H=Path.home(); ROOT=H/'我的文件'; MGMT=ROOT/'90 文件管理'
STATE=H/'Library/Application Support/PersonalFileBackup'
CLOUD=H/'Library/Mobile Documents/com~apple~CloudDocs/本机资料备份'
REPO=STATE/'restic'; KEY=STATE/'recovery-key.txt'; GIT=STATE/'github'
REPORT=MGMT/'恢复与备份'; RESTIC='/opt/homebrew/bin/restic'; GH='/opt/homebrew/bin/gh'
REMOTE='https://github.com/liucg9923/personal-files-backup.git'
SKIP_DIRS={'.git','node_modules','__pycache__','site-packages','.cache','.venv','venv','research_env','venv-gns3-server','.pytest_cache','vendor','dist','build'}
TEXT_EXT={'.md','.txt','.py','.sh','.command','.js','.mjs','.ts','.tsx','.jsx','.css','.html','.json','.yaml','.yml','.toml','.ini','.cfg','.conf','.c','.h','.cpp','.hpp','.java','.rs','.go','.swift','.sql','.csv','.tsv','.ipynb','.tex','.bib','.drawio','.xml','.svg','.puml','.mermaid','.code-workspace'}
SECRET=re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----|(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{35,}|AKIA[0-9A-Z]{16})|["\x27]?(?:api[_-]?key|access[_-]?token|auth[_-]?token|password|secret[_-]?key)["\x27]?\s*[:=]\s*["\x27]([^"\x27\s]{12,})["\x27]',re.I)

def now():return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def write_json(p,v):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.tmp');tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2));tmp.replace(p)
def run(args,cwd=None,check=True):
 p=subprocess.run([str(x) for x in args],cwd=cwd,text=True,capture_output=True)
 if check and p.returncode:raise RuntimeError(str(args[0])+' failed: '+p.stderr[-2000:])
 return p
def restic(*args):return run([RESTIC,'-r',REPO,'-p',KEY,*args])
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def init():
 STATE.mkdir(parents=True,exist_ok=True);STATE.chmod(0o700);REPORT.mkdir(parents=True,exist_ok=True)
 if not KEY.exists():
  import secrets
  fd=os.open(KEY,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
  with os.fdopen(fd,'w') as f:f.write(secrets.token_urlsafe(48)+'\n')
 if not (REPO/'config').exists():restic('init')

def prepare():
 # 数据库一致性导出，不复制运行中的 PostgreSQL 原始数据目录。
 dest=STATE/'consistent-data';dest.mkdir(exist_ok=True)
 pg='/opt/homebrew/opt/postgresql@18/bin/'
 dbs=run([pg+'psql','-XAt','-d','postgres','-c',"select datname from pg_database where not datistemplate order by 1"]).stdout.splitlines()
 for db in dbs:
  tmp=dest/(db+'.dump.tmp');run([pg+'pg_dump','-Fc','-f',tmp,db]);tmp.replace(dest/(db+'.dump'))
  run([pg+'pg_restore','--list',dest/(db+'.dump')])
 for source,label in [(H/'Zotero/zotero.sqlite','zotero.sqlite')]:
  if source.exists():
   with sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True) as a,sqlite3.connect(dest/label) as b:a.backup(b)
 # 可重装环境只保存依赖清单。
 envs=[H/'cpi',ROOT/'20 科研/研究项目/医学图像分割训练/.venv-research',ROOT/'20 科研/研究项目/医学图像分割训练/research_env',H/'GNS3-NetLab/venv-gns3-server']
 for n,p in enumerate(envs):
  exe=p/'bin/python'
  if exe.exists():
   r=run([exe,'-m','pip','freeze'],check=False)
   (dest/('environment-'+str(n)+'.txt')).write_text('# '+str(p)+'\n'+r.stdout+'\n'+r.stderr)
 write_json(dest/'databases.json',{'created':now(),'postgres_databases':dbs})
 return dest

def git_snapshot():
 if not (GIT/'.git').exists():
  GIT.mkdir(parents=True,exist_ok=True);run(['git','init','-b','main',GIT]);run(['git','-C',GIT,'remote','add','origin',REMOTE])
 run(['git','-C',GIT,'config','core.quotePath','false'])
 run(['git','-C',GIT,'config','user.name','liucg9923'])
 run(['git','-C',GIT,'config','user.email','136205861+liucg9923@users.noreply.github.com'])
 # 防止被意外改成公开仓库后继续上传个人文件。
 meta=json.loads(run([GH,'api','repos/liucg9923/personal-files-backup']).stdout)
 if not meta.get('private'):raise RuntimeError('备份仓库不是私有仓库，已停止上传')
 included=[];excluded=[];expected=set()
 source_roots=[ROOT/x for x in ['10 学习','20 科研','30 生活','90 文件管理']]
 for root in source_roots:
  for d,ds,fs in os.walk(root,followlinks=False):
   ds[:]=[x for x in ds if x not in SKIP_DIRS and not x.startswith(('.venv','venv-')) and not (Path(d)/x).is_symlink()]
   for n in sorted(fs):
    p=Path(d)/n;rel=p.relative_to(ROOT)
    if p.is_symlink():continue
    if p.suffix.lower() not in TEXT_EXT and n not in {'Makefile','Dockerfile','LICENSE','requirements.txt'}:continue
    if any(x in p.parts for x in ['迁移记录','恢复与备份','backups','旧版参考_v1.1']):continue
    if n.startswith('.') or any(s in n.lower() for s in ['credential','recovery-key','.env','password','secret']):
     excluded.append({'path':str(rel),'reason':'凭据名称'});continue
    size=p.stat().st_size
    if size>2*1024*1024:
     excluded.append({'path':str(rel),'reason':'超过 Git 文本快照单文件 2 MiB 阈值','bytes':size});continue
    b=p.read_bytes()
    if SECRET.search(b):
     excluded.append({'path':str(rel),'reason':'命中凭据模式，仅由私密快照覆盖'});continue
    if b'\x00' in b[:8192]:continue
    q=GIT/'files'/rel;q.parent.mkdir(parents=True,exist_ok=True)
    if not q.exists() or q.read_bytes()!=b:q.write_bytes(b)
    expected.add(q);included.append({'source':str(p),'backup':'files/'+str(rel),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
 for p in [ROOT/'AGENTS.md',ROOT/'从这里开始.md',REPORT/'备份与恢复说明.md']:
  if p.exists():
   rel=p.relative_to(ROOT);q=GIT/'files'/rel;q.parent.mkdir(parents=True,exist_ok=True);b=p.read_bytes()
   if SECRET.search(b):raise RuntimeError('管理文档命中凭据检查，停止提交')
   if not q.exists() or q.read_bytes()!=b:q.write_bytes(b)
   expected.add(q);included.append({'source':str(p),'backup':'files/'+str(rel),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
 # 删除只作用于专用 Git 暂存副本；原文件和历史提交不删除。
 if (GIT/'files').exists():
  for p in (GIT/'files').rglob('*'):
   if p.is_file() and p not in expected:p.unlink()
 total=sum(x['bytes'] for x in included)
 if total>500*1024*1024:raise RuntimeError('Git 快照超过 500 MiB，停止提交以检查范围')
 write_json(GIT/'manifest.json',{'files':included,'excluded_from_git':excluded,'note':'这里只覆盖精选文本和代码。二进制、大文件、归档与 Git 历史由 restic/iCloud 覆盖。'})
 (GIT/'README.md').write_text('''# 个人文件备份与恢复\n\n这是 liucg9923 的私有文件备份仓库。\n\n- `files/`：按本机“学习、科研、生活”结构保存的文本、代码和管理脚本快照。\n- `manifest.json`：逐文件来源、大小和 SHA-256，以及 Git 排除清单。\n- 笔记主库：[obsidian-vault](https://github.com/liucg9923/obsidian-vault)。\n- 历史代码：[history-archive](https://github.com/liucg9923/history-archive)。\n- PDF、Office、视频、图片、数据库、虚拟机、原有 Git 仓库历史等在 iCloud Drive 的“本机资料备份”。\n\n## 新电脑恢复\n\n1. 登录原 Apple 账号，下载 iCloud Drive／本机资料备份全部内容。\n2. 阅读其中“恢复说明.md”，使用恢复密钥文件和 restic 将指定快照恢复到一个新目录。\n3. 克隆本仓库以及 obsidian-vault，可单独恢复文本和笔记。\n4. 核对清单后再归位。不要直接覆盖新电脑上的同名文件。\n\n## 运行策略\n\n本机先创建一致性数据库导出和 restic 快照，再把不可变备份对象复制到 iCloud。复制不删除云端已有对象。Git 提交不强推，不改写历史，不自动拉取合并覆盖源文件。iCloud 上传完成需要另外检查；本地写入云盘目录不代表已上传成功。\n\n恢复密钥不进入 GitHub；位于个人 iCloud 备份目录中。账号访问权限是这份备份的主要保密边界。\n''')
 run(['git','-C',GIT,'add','--all'])
 if run(['git','-C',GIT,'diff','--cached','--quiet'],check=False).returncode:
  run(['git','-C',GIT,'commit','-m','备份个人资料 '+now()])
 run(['git','-C',GIT,'push','-u','origin','main'])
 head=run(['git','-C',GIT,'rev-parse','HEAD']).stdout.strip()
 remote=run(['git','-C',GIT,'ls-remote','origin','refs/heads/main']).stdout.split()[0]
 if head!=remote:raise RuntimeError('GitHub 提交校验不一致')
 result={'time':now(),'files':len(included),'bytes':total,'excluded':len(excluded),'commit':head,'remote_verified':True,'url':REMOTE[:-4]}
 write_json(REPORT/'GitHub备份状态.json',result);return result

def sources():
 return [ROOT,H/'Documents',H/'Downloads',H/'Desktop',H/'Movies',H/'Music',H/'Pictures',H/'Zotero',H/'calibre 書庫',H/'GNS3-NetLab',H/'Downloads/个人/同步空间',H/'Library/Eudb_en',H/'Library/Containers/com.utmapp.UTM/Data/Documents',H/'.colima',STATE/'consistent-data']

def cloud_copy():
 # restic 只在本地运行；备份事务完成后复制不可变对象，快照最后发布。
 # 不使用 --delete，不进行 forget/prune，不把同步延迟误判为远端完成。
 CLOUD.mkdir(parents=True,exist_ok=True);target=CLOUD/'restic';target.mkdir(exist_ok=True)
 recovery=CLOUD/'恢复密钥.txt'
 if not recovery.exists():shutil.copyfile(KEY,recovery);recovery.chmod(0o600)
 elif recovery.read_bytes()!=KEY.read_bytes():raise RuntimeError('iCloud 恢复密钥与本地不一致，拒绝覆盖')
 items=[]
 for p in REPO.rglob('*'):
  if p.is_file() and 'locks' not in p.relative_to(REPO).parts:items.append(p)
 items.sort(key=lambda p:('snapshots' in p.relative_to(REPO).parts,str(p)))
 copied=0;manifest=[]
 for p in items:
  rel=p.relative_to(REPO);q=target/rel;q.parent.mkdir(parents=True,exist_ok=True)
  size=p.stat().st_size
  if not q.exists():
   tmp=q.with_name(q.name+'.partial');shutil.copyfile(p,tmp)
   # Copy verified against content-addressed restic SHA for immutable objects.
   if re.fullmatch('[0-9a-f]{64}',p.name) and sha(tmp)!=p.name:
    raise RuntimeError('云盘复制 SHA-256 不一致: '+str(rel))
   tmp.replace(q);copied+=size
  elif q.stat().st_size!=size:raise RuntimeError('iCloud 中已有备份对象大小不一致: '+str(rel))
  manifest.append({'path':'restic/'+str(rel),'bytes':size})
 (CLOUD/'恢复说明.md').write_text('''# 本机资料备份恢复\n\n这里是版本化备份，不是工作目录。不要修改 restic 内部文件。\n\n## 电脑损坏后\n\n1. 用原 Apple 账号下载本目录全部文件，确认云朵图标消失。\n2. 从 restic 官方渠道安装 restic（Mac 可用 `brew install restic`）。\n3. 在本目录打开终端：\n\n```sh\nrestic -r ./restic -p ./恢复密钥.txt snapshots\nrestic -r ./restic -p ./恢复密钥.txt check\nrestic -r ./restic -p ./恢复密钥.txt restore latest --sparse --target ~/恢复出来的文件\n```\n\n若要恢复旧版，把 latest 换成 snapshots 列出的快照 ID。先恢复到新目录，核对后再移动。--sparse 保留虚拟磁盘的稀疏存储，避免写入大量空白空间。\n\nGitHub 私有仓库 personal-files-backup 可独立取回文本和代码；obsidian-vault 保存笔记。\n\n## 密钥和覆盖边界\n\n恢复密钥保存在同一个个人 iCloud 目录，以便原电脑损坏后仍能恢复。因此这套设计依靠 Apple 账号访问控制保密，不声称能抵抗 Apple 账号失窃。建议另保存一份离线副本。\n\n备份覆盖本机主要个人资料、本机已下载的照片图库、课程视频、Git 历史、停止状态的 UTM/Colima 虚拟机、PostgreSQL 一致性导出及 Zotero。系统、应用安装包内部、可重装环境和缓存不是整机镜像覆盖范围。iCloud 中尚未下载的历史文件也不等于已有独立备份。\n\n没有自动删除历史快照。今后容量不足时，先检查保留策略，再手工清理。\n''')
 result={'time':now(),'copied_bytes':copied,'repository_files':len(manifest),'repository_bytes':sum(x['bytes'] for x in manifest),'cloud_upload_status':'pending_verification','files':manifest}
 write_json(CLOUD/'复制清单.json',result);write_json(REPORT/'iCloud备份状态.json',{k:v for k,v in result.items() if k!='files'})
 return result

def full_backup():
 init();fd=(STATE/'run.lock').open('w')
 try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:raise RuntimeError('另一个备份正在运行')
 status={'started':now(),'state':'running'};write_json(REPORT/'最近运行.json',status)
 try:
  required=[ROOT,ROOT/'10 学习',ROOT/'20 科研',ROOT/'30 生活',H/'Documents/庚']
  if any(not p.is_dir() for p in required):raise RuntimeError('关键备份来源缺失，停止以避免提交空快照')
  if shutil.disk_usage(STATE).free<8*1024**3:raise RuntimeError('本机可用空间少于 8 GiB，停止新增快照，保留已有备份')
  status['warnings']=[]
  print('准备数据库导出',flush=True)
  try:prepare()
  except Exception as e:status['warnings'].append('数据库或依赖导出失败；本轮可能只保留旧导出：'+str(e))
  print('推送 GitHub 私有文本快照',flush=True)
  try:status['github']=git_snapshot()
  except Exception as e:status['warnings'].append('GitHub 推送失败；继续进行文件快照：'+str(e))
  utm_running=run(['/usr/bin/pgrep','-f','qemu-system|com.utmapp.UTM|Virtualization.VirtualMachine'],check=False).returncode==0
  colima_running=False
  if Path('/opt/homebrew/bin/colima').exists():
   colima_running=run(['/opt/homebrew/bin/colima','status'],check=False).returncode==0
  src=[p for p in sources() if p.exists()]
  if utm_running:src=[p for p in src if 'com.utmapp.UTM' not in str(p)]
  if colima_running:src=[p for p in src if p!=H/'.colima']
  if utm_running:status['warnings'].append('其他虚拟机运行中：本轮跳过 UTM 虚拟磁盘，旧快照仍保留')
  if colima_running:status['warnings'].append('Colima 运行中：本轮跳过 Colima 虚拟磁盘，旧快照仍保留')
  exclusions=['**/node_modules','**/__pycache__','**/.DS_Store','**/.venv*','**/venv-*','**/research_env','**/.cache','**/.pytest_cache','**/site-packages',str(REPORT/'最近运行.json')]
  config={'sources':[str(p) for p in src],'excluded_patterns':exclusions,'vm_omitted_because_running':utm_running or colima_running,'utm_omitted_because_running':utm_running,'colima_omitted_because_running':colima_running,'does_not_follow_symlinks':True}
  write_json(REPORT/'备份范围.json',config)
  args=[RESTIC,'-r',str(REPO),'-p',str(KEY),'backup','--json','--exclude-caches','--exclude-cloud-files','--host','liucg-mac','--tag','personal-files','--pack-size','64']
  for x in exclusions:args+=['--exclude',x]
  args +=[str(p) for p in src]
  print('创建 restic 快照',flush=True)
  log=STATE/('restic-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.jsonl')
  with log.open('w') as f:
   proc=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT)
  status['restic_exit_code']=proc.returncode
  if proc.returncode:raise RuntimeError('restic 未完整成功，检查日志 '+str(log))
  last=[json.loads(l) for l in log.read_text().splitlines() if l.startswith('{')]
  summary=next((x for x in reversed(last) if x.get('message_type')=='summary'),{})
  status['restic_summary']=summary;write_json(REPORT/'快照状态.json',summary)
  print('检查 restic 结构',flush=True);restic('check')
  print('复制已验证对象到 iCloud；等待系统上传',flush=True)
  cloud=cloud_copy();status['icloud']={k:v for k,v in cloud.items() if k!='files'}
  status['state']='degraded' if status['warnings'] else 'local_and_github_complete_icloud_upload_pending';status['finished']=now()
  write_json(REPORT/'最近运行.json',status);print(json.dumps(status,ensure_ascii=False),flush=True)
 except Exception as e:
  status.update(state='failed',error=str(e),finished=now());write_json(REPORT/'最近运行.json',status);raise

def main():
 a=argparse.ArgumentParser();a.add_argument('action',choices=['run','git','cloud-copy','check','snapshots']);args=a.parse_args()
 if args.action=='run':full_backup()
 elif args.action=='git':init();print(json.dumps(git_snapshot(),ensure_ascii=False))
 elif args.action=='cloud-copy':init();print(json.dumps({k:v for k,v in cloud_copy().items() if k!='files'},ensure_ascii=False))
 else:init();print(restic(args.action).stdout)
if __name__=='__main__':main()
