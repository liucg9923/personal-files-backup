#!/usr/bin/env python3
"""Deploy and start only the two approved new studies. Refuses an existing output root."""
import argparse, json, subprocess, shlex, sys
from pathlib import Path
B=Path(__file__).resolve().parent
manifest=json.loads((B/'已确认执行配置.json').read_text())
payload={'manifest':manifest,'adapter':(B/'启动保护.py').read_text()}
remote=r"""
import ast,datetime,hashlib,json,os,shlex,subprocess,sys
from pathlib import Path
payload=json.load(sys.stdin);m=payload['manifest'];root=Path(m['remote_root']);code=Path(m['code_dir'])
assert set(m['workers'])=={'mse','pcc'}
assert not root.exists(), 'New output root already exists; inspect it instead of blindly launching again'
for name,expected in m['code_sha256'].items():
 assert hashlib.sha256((code/name).read_bytes()).hexdigest()==expected, 'Reviewed code changed: '+name
ast.parse(payload['adapter'])
subprocess.run(['tmux','-V'],check=True,capture_output=True,text=True)
gpus=subprocess.run(['nvidia-smi','--query-gpu=index,uuid,memory.used','--format=csv,noheader,nounits'],check=True,capture_output=True,text=True).stdout
compute=subprocess.run(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader,nounits'],check=True,capture_output=True,text=True).stdout
available={f[1]:(int(f[0]),int(f[2])) for line in gpus.splitlines() if len(f:=[x.strip() for x in line.split(',')])==3}
for metric,spec in m['workers'].items():
 assert available[spec['gpu_uuid']][0]==spec['gpu_index']
 assert available[spec['gpu_uuid']][1]<200, f"GPU memory already occupied: {metric}"
 assert not any(line.split(',')[0].strip()==spec['gpu_uuid'] for line in compute.splitlines()), f"GPU compute process already present: {metric}"
 result=subprocess.run(['tmux','has-session','-t',spec['session_name']],capture_output=True)
 assert result.returncode!=0, 'Target tmux session already exists'
root.mkdir();(root/'logs').mkdir()
(root/'recovery_manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
(root/'run_guarded_search.py').write_text(payload['adapter'])
for metric,spec in m['workers'].items():
 command=shlex.join([m['python'],'-B','-u',str(root/'run_guarded_search.py'),metric])
 contents='#!/bin/bash\nset -eu\ncd '+shlex.quote(str(code))+'\nexport PYTHONDONTWRITEBYTECODE=1\nexec '+command+' >> '+shlex.quote(spec['log'])+' 2>&1\n'
 path=root/f'launch_{metric}.sh';path.write_text(contents);path.chmod(0o700)
result={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'remote_root':str(root),'gpu_snapshot':gpus,'started_sessions':[]}
for metric,spec in m['workers'].items():
 subprocess.run(['tmux','new-session','-d','-s',spec['session_name'],shlex.join(['/bin/bash',str(root/f'launch_{metric}.sh')])],check=True)
 result['started_sessions'].append(spec['session_name'])
 (root/'launch_receipt.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
"""
parser=argparse.ArgumentParser()
parser.add_argument('--via-mini', help='SSH alias for the authorized Mac mini; uses its existing lige key.')
options=parser.parse_args()
ssh_options=['-o','BatchMode=yes','-o','ConnectTimeout=12','-o','StrictHostKeyChecking=yes']
remote_command='python3 -B -c '+shlex.quote(remote)
if options.via_mini:
 command=['ssh',*ssh_options,options.via_mini,shlex.join(['ssh',*ssh_options,'lige',remote_command])]
else:
 command=['ssh',*ssh_options,'lige',remote_command]
result=subprocess.run(command,input=json.dumps(payload),capture_output=True,text=True,timeout=70)
(B/'启动返回.txt').write_text(result.stdout+result.stderr)
print(result.stdout);print(result.stderr,file=sys.stderr)
sys.exit(result.returncode)
