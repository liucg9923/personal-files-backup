from pathlib import Path, PurePosixPath
import io
import json
import shlex
import subprocess
import tarfile

LOCAL = Path(__file__).resolve().parent
REMOTE = '/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919/validation_runs'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', 'lige']

def remote_python(script, data=b''):
    return subprocess.run(
        [*SSH, 'python3 -c ' + shlex.quote(script)], input=data,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True,
    ).stdout

baseline = json.loads((LOCAL / 'source_baseline.json').read_text())
integrity = json.loads(remote_python('''
from pathlib import Path
import sys,json,hashlib
root=Path('/data/lizongming/DeepRSMA/CoPRA_data')
baseline=json.load(sys.stdin)
result={}
for name in baseline:
    p=root/name
    result[name]=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
print(json.dumps(result))
''', json.dumps(baseline).encode()))
(LOCAL / 'source_after_trial.json').write_text(json.dumps(integrity, indent=2))
changes = [name for name, sha in baseline.items() if integrity.get(name) != sha]
(LOCAL / 'source_integrity.json').write_text(json.dumps({
    'files_checked': len(baseline), 'changed_or_missing_files': changes,
    'all_original_files_unchanged': not changes,
}, indent=2))

payload = remote_python('''
from pathlib import Path
import sys,tarfile,json
r=Path(%r)
assert json.loads((r/'initial_trial_status.json').read_text())['result']=='passed'
assert (r/'gpu_trial_audit.json').is_file()
with tarfile.open(fileobj=sys.stdout.buffer,mode='w|') as archive:
    for p in sorted(r.rglob('*')):
        if p.is_file() and p.suffix in {'.json','.jsonl','.csv','.log','.npz'}:
            archive.add(p,arcname=str(p.relative_to(r)),recursive=False)
''' % REMOTE)

files = []
with tarfile.open(fileobj=io.BytesIO(payload), mode='r:') as archive:
    for member in archive:
        name = PurePosixPath(member.name)
        if not member.isfile() or name.is_absolute() or '..' in name.parts:
            raise ValueError(f'Unexpected archive member: {member.name}')
        destination = LOCAL.joinpath(*name.parts)
        content = archive.extractfile(member).read()
        if destination.exists():
            if destination.read_bytes() != content:
                raise FileExistsError(destination)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        files.append(str(name))
print(json.dumps({'evidence_files_downloaded':len(files),
                  'original_files_checked':len(baseline),
                  'original_changes':changes},indent=2))
