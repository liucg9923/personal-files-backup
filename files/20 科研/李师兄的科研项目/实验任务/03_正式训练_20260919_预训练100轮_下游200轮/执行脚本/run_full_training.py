from pathlib import Path
import datetime
import fcntl
import hashlib
import json
import os
import re
import subprocess
import time
import traceback

ROOT = Path('/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919')
OUT = ROOT / 'full_runs/20260919_seed42_pre100_down200'
PYTHON = '/data/lizongming/miniconda3/envs/dassl/bin/python'
GPU_UUID = 'GPU-031bd983-defc-3932-da25-068f698b4480'
os.environ.update(CUDA_VISIBLE_DEVICES=GPU_UUID, PYTHONDONTWRITEBYTECODE='1',
                  PYTHONUNBUFFERED='1', OMP_NUM_THREADS='4', MKL_NUM_THREADS='4')
os.chdir(ROOT)
lock = (OUT / '.run.lock').open('a')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
if (OUT / 'status.json').exists():
    raise RuntimeError('Existing run status; refusing an accidental duplicate launch')

def now():
    return datetime.datetime.now().astimezone().isoformat()

status = {'run_id': OUT.name, 'started': now(), 'state': 'preflight', 'seed': 42,
          'physical_gpu_index': 5, 'gpu_uuid': GPU_UUID,
          'pretrain_epochs_per_stage': 100, 'downstream_epochs_per_fold': 200,
          'downstream_patience': 201, 'datasets': ['PRA201', 'PRA310'],
          'initialization': 'fresh_seed42_not_optimizer_resume', 'steps': []}

def save():
    status['updated'] = now()
    tmp = OUT / 'status.json.tmp'
    tmp.write_text(json.dumps(status, indent=2))
    tmp.replace(OUT / 'status.json')

def verify_inputs():
    original = json.loads((OUT / 'source_baseline.json').read_text())
    delivered = json.loads((OUT / 'delivered_files.json').read_text())
    bad = []
    for base, manifest in [(ROOT.parent, original), (ROOT, delivered)]:
        for name, digest in manifest.items():
            p = base / name
            if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != digest:
                bad.append(str(p))
    if bad:
        raise RuntimeError('Input files differ from verified baseline: ' + repr(bad))
    status['input_verification'] = {'original_files': len(original),
                                    'delivered_files': len(delivered), 'passed': True}
    save()

def gpu_processes():
    rows = subprocess.check_output(
        ['nvidia-smi', '--query-compute-apps=gpu_uuid,pid,used_gpu_memory',
         '--format=csv,noheader,nounits'], text=True, timeout=15)
    result = []
    for row in rows.splitlines():
        uuid, pid, mem = [part.strip() for part in row.split(',')]
        if uuid == GPU_UUID:
            result.append({'pid': int(pid), 'memory_MiB': int(mem)})
    return result

def progress(log):
    with log.open('rb') as f:
        f.seek(max(0, log.stat().st_size - 24000))
        lines = f.read().decode(errors='replace').splitlines()
    result = {}
    for line in lines:
        if line.startswith('{'):
            try:
                row = json.loads(line)
                if 'epoch' in row:
                    result = {k: row[k] for k in ['stage', 'epoch', 'loss', 'active_codes', 'perplexity']}
            except (ValueError, KeyError):
                pass
        match = re.match(r'FOLD (\d+):', line)
        if match:
            result = {'fold': int(match.group(1))}
        match = re.match(r'ep\s+(\d+)\s', line)
        if match:
            result.update(epoch=int(match.group(1)), latest_logged_metrics=line)
    return result

def train(name, arguments):
    while gpu_processes():
        status.update(state='waiting_for_gpu', waiting_since=status.get('waiting_since', now()))
        save()
        time.sleep(30)
    status.pop('waiting_since', None)
    step = {'name': name, 'command': [PYTHON, '-B', *arguments], 'started': now(),
            'sampled_peak_process_mib': 0}
    status['steps'].append(step)
    status.update(state='training', active_step=name)
    save()
    log = OUT / (name + '.log')
    start = time.monotonic()
    with log.open('x') as output:
        child = subprocess.Popen(step['command'], stdout=output, stderr=subprocess.STDOUT)
        step['pid'] = child.pid
        save()
        while child.poll() is None:
            try:
                processes = gpu_processes()
                own = [p['memory_MiB'] for p in processes if p['pid'] == child.pid]
                if own:
                    step['sampled_peak_process_mib'] = max(step['sampled_peak_process_mib'], max(own))
                step['other_gpu_processes'] = [p for p in processes if p['pid'] != child.pid]
                step['progress'] = progress(log)
            except Exception as exc:
                step['monitor_note'] = str(exc)
            save()
            time.sleep(10)
        code = child.wait()
    step.update(returncode=code, finished=now(), seconds=round(time.monotonic()-start, 2),
                progress=progress(log))
    save()
    if code:
        raise RuntimeError(f'{name} exited with code {code}; inspect {log.name}')

try:
    verify_inputs()
    train('pretrain_all310_100ep', [
        'pretrain_codebooks.py', '--seed', '42', '--device', 'cuda:0',
        '--epochs', '100', '--batch-size', '2', '--out-dir', str(OUT/'pretrain_all310_100ep')])
    for dataset in ['PRA201', 'PRA310']:
        name = f'{dataset.lower()}_5fold_200ep_amp'
        train(name, ['train.py', '--dataset', dataset, '--seed', '42',
                     '--pretrained', str(OUT/'pretrain_all310_100ep/pretrained_codebooks.pt'),
                     '--epochs', '200', '--patience', '201', '--batch-size', '8',
                     '--eval-batch-size', '8', '--num-workers', '2', '--gpu', '0',
                     '--out-dir', str(OUT/name)])
    status.update(state='auditing', training_finished=now())
    save()
    env = dict(os.environ, CUDA_VISIBLE_DEVICES='')
    with (OUT/'audit.log').open('x') as output:
        subprocess.run([PYTHON, '-B', str(OUT/'audit_full_training.py')],
                       env=env, stdout=output, stderr=subprocess.STDOUT, check=True)
    status.update(state='complete', result='passed', finished=now())
except Exception as exc:
    status.update(state='failed', result='failed', error=str(exc),
                  traceback=traceback.format_exc(), finished=now())
finally:
    save()
