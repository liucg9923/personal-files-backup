#!/usr/bin/env python3
import argparse,datetime,json,shlex,subprocess
from pathlib import Path
B=Path(__file__).resolve().parent
m=json.loads((B/'已确认执行配置.json').read_text())
remote=r"""
import datetime,json,math,sqlite3,subprocess,hashlib
from pathlib import Path
m=MANIFEST
root=Path(m['remote_root'])
def sql_states(db):
 if not db.exists():return None
 con=sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)
 try:return dict(con.execute('select state,count(*) from trials group by state').fetchall())
 finally:con.close()
def finite(v):
 if isinstance(v,float):return math.isfinite(v)
 if isinstance(v,dict):return all(finite(x) for x in v.values())
 if isinstance(v,list):return all(finite(x) for x in v)
 return True
out={'checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'workers':{},'remote_root':str(root)}
for metric,spec in m['workers'].items():
 d=root/('PRA201_'+metric);log=Path(spec['log']);pidfile=d/'worker.pid'
 w={'worker_pid':pidfile.read_text().strip() if pidfile.exists() else None,'states':sql_states(d/'study.sqlite3'),'launcher_tail':log.read_text()[-5000:] if log.exists() else None,'trials':[]}
 if (d/'protocol.json').exists():w['protocol']=json.loads((d/'protocol.json').read_text())
 for td in sorted((d/'trials').glob('trial_*'))[-3:]:
  item={'directory':str(td),'history':[],'params':json.loads((td/'params.json').read_text()) if (td/'params.json').exists() else None}
  trlog=td/'train.log';item['log_tail']=trlog.read_text()[-7000:] if trlog.exists() else None
  for h in sorted(td.rglob('history.jsonl')):
   rows=[];partial=False
   for line in h.read_text().splitlines():
    try:rows.append(json.loads(line))
    except json.JSONDecodeError:partial=True
   item['history'].append({'path':str(h),'count':len(rows),'last':rows[-1] if rows else None,'all_finite':all(finite(x) for x in rows),'partial_line':partial,'mtime':h.stat().st_mtime})
  item['checkpoint_files']=[{'name':str(p.relative_to(td)),'bytes':p.stat().st_size} for p in td.rglob('best_val_*.pt')]
  w['trials'].append(item)
 source=Path(spec['source_directory'])/'study.sqlite3';w['original_study']={'states':sql_states(source),'db_mtime':source.stat().st_mtime}
 out['workers'][metric]=w
for label,cmd in [('gpu',['nvidia-smi','--query-gpu=index,uuid,memory.used,memory.total,utilization.gpu','--format=csv,noheader']),('gpu_processes',['nvidia-smi','--query-compute-apps=gpu_uuid,pid,used_memory','--format=csv,noheader']),('tmux',['tmux','list-sessions']),('disk',['df','-h',str(root)])]:
 p=subprocess.run(cmd,capture_output=True,text=True);out[label]=p.stdout+p.stderr
allps=subprocess.run(['ps','-eo','pid,ppid,etimes,args'],capture_output=True,text=True,check=True).stdout.splitlines()
out['related_processes']=[line for line in allps if 'python3 -B -c' not in line and (str(root) in line or any(line.split() and line.split()[0]==str(pid) for pid in [3854882,3855091]))]
out['code_hashes']={name:hashlib.sha256((Path(m['code_dir'])/name).read_bytes()).hexdigest() for name in m['code_sha256']}
print(json.dumps(out,ensure_ascii=False,indent=2))
""".replace('MANIFEST',repr(m))
ap=argparse.ArgumentParser();ap.add_argument('--via-mini');a=ap.parse_args()
opts=['-o','BatchMode=yes','-o','ConnectTimeout=12','-o','StrictHostKeyChecking=yes']
command='python3 -B -c '+shlex.quote(remote)
args=['ssh',*opts,'lige',command] if not a.via_mini else ['ssh',*opts,a.via_mini,shlex.join(['ssh',*opts,'lige',command])]
p=subprocess.run(args,capture_output=True,text=True,timeout=45)
if p.returncode:raise SystemExit(p.stderr)
d=json.loads(p.stdout)
(B/'最新启动核验.json').write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
print('checked_utc:',d['checked_utc'])
for metric,w in d['workers'].items():
 print(metric,'worker',w['worker_pid'],'states',w['states'],'old_states',w['original_study']['states'])
 for t in w['trials']:
  print('trial',t['directory'],'params',t['params'])
  for h in t['history']:print(json.dumps(h,ensure_ascii=False))
  print('checkpoints:',len(t['checkpoint_files']))
  print(t['log_tail'])
print(d['gpu']);print(d['gpu_processes']);print(d['tmux']);print('\n'.join(d['related_processes']))
