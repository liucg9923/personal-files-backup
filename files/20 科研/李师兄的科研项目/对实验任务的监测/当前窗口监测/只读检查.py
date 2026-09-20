"""Read the authorized run only; write monitoring records only beside this file."""
from pathlib import Path
from datetime import datetime, timezone
import json
import math
import hashlib
import shlex
import subprocess

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parents[1]
RUN = PROJECT / '实验任务/03_正式训练_20260919_预训练100轮_下游200轮'

PROBE = r'''
from pathlib import Path
from datetime import datetime, timezone
import csv, hashlib, json, math, os, shutil, subprocess, sys
r = Path(sys.argv[1])
errors = []
def read_json(p):
    if not p.exists(): return None
    try: return json.loads(p.read_text())
    except Exception as e:
        errors.append({'file': str(p.relative_to(r)), 'error': str(e)})
        return None
def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=10)
        return {'returncode': p.returncode, 'stdout': p.stdout.strip(), 'stderr': p.stderr.strip()[:500]}
    except Exception as e: return {'error': str(e)}
def finite(x):
    if isinstance(x, float): return math.isfinite(x)
    if isinstance(x, dict): return all(finite(v) for v in x.values())
    if isinstance(x, list): return all(finite(v) for v in x)
    return True
s = read_json(r/'status.json')
if not s: raise RuntimeError('Run status unavailable')
step = (s.get('steps') or [{}])[-1]
pid = step.get('pid')
process = {'pid': pid, 'exists': False, 'matches_run': False}
if isinstance(pid, int) and pid > 0:
    p = Path('/proc')/str(pid)/'cmdline'
    if p.exists():
        cmd = p.read_bytes().replace(b'\0', b' ').decode(errors='replace')
        process.update(exists=True, matches_run=str(r) in cmd)
disk = shutil.disk_usage(r)
names = ['pretrain_all310_100ep', 'pra201_5fold_200ep_amp', 'pra310_5fold_200ep_amp', 'audit']
logs = {}
for name in names:
    p = r/(name+'.log')
    if p.exists():
        st = p.stat()
        with p.open('rb') as f:
            f.seek(max(0, st.st_size-12000))
            tail = f.read().decode(errors='replace')
        logs[name] = {'bytes': st.st_size, 'mtime': st.st_mtime, 'tail': tail}
pretrain = {}
p = r/'pretrain_all310_100ep/history.jsonl'
if p.exists():
    rows = []
    for line in p.read_text().splitlines():
        try: rows.append(json.loads(line))
        except ValueError: errors.append({'file':str(p.relative_to(r)), 'error':'Incomplete or invalid history line'})
    for stage in ['protein', 'rna', 'complex']:
        part = [x for x in rows if x.get('stage') == stage]
        if part:
            pretrain[stage] = {'count':len(part), 'first':part[0], 'recent':part[-5:],
                              'all_finite':finite(part),
                              'all_structures_310':all(x.get('structures_seen') == 310 for x in part)}
downstream = {}
for name in names[1:3]:
    path = r/name
    if not path.exists(): continue
    folds = {}
    for k in range(5):
        history = read_json(path/f'fold_{k}/history.json')
        if history is not None:
            folds[str(k)] = {'count':len(history), 'recent':history[-5:], 'all_finite':finite(history),
                             'metrics':read_json(path/f'fold_{k}/test_metrics.json')}
    protocol = read_json(path/'run_protocol.json')
    if protocol:
        protocol = {k:protocol[k] for k in ['train_args','selection','note','smoke_test'] if k in protocol}
    downstream[name] = {'folds':folds, 'summary':read_json(path/'summary.json'), 'protocol':protocol}
audit = read_json(r/'full_training_audit.json')
audit_brief = None
if audit:
    audit_brief = {k:audit.get(k) for k in ['all_checks_passed','pretrain_epochs_verified',
                 'original_changed_files','delivered_code_changed_files','summary']}
pre_cfg = read_json(r/'pretrain_all310_100ep/config.json') or {}
pre_protocol = pre_cfg.get('protocol') or {}
pre_ids = set(str(x).strip() for x in pre_protocol.get('structure_ids',[]))
splits = {}
for dataset in ['PRA201','PRA310']:
    path = r.parents[2]/'PRA310/splits'/(dataset+'.csv')
    with path.open(newline='') as f: rows = list(csv.DictReader(f))
    folds = {}
    for k in range(5):
        counts = {}
        val_ids = set()
        for row in rows:
            label = row.get('fold_'+str(k),'').strip().lower()
            counts[label] = counts.get(label,0)+1
            if label == 'val': val_ids.add(row['PDB'].strip())
        folds[str(k)] = {'counts':counts,'validation_structure_overlap_with_pretraining':len(val_ids & pre_ids)}
    splits[dataset] = folds
print(json.dumps({'remote_checked_utc':datetime.now(timezone.utc).isoformat(), 'status':s,
      'training_process':process,
      'gpu':command(['nvidia-smi','-i',s['gpu_uuid'],'--query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu','--format=csv,noheader,nounits']),
      'gpu_processes':command(['nvidia-smi','-i',s['gpu_uuid'],'--query-compute-apps=pid,used_gpu_memory','--format=csv,noheader,nounits']),
      'disk':{'free_bytes':disk.free,'total_bytes':disk.total}, 'logs':logs,
      'pretrain':pretrain,'downstream':downstream,'audit':audit_brief,'read_errors':errors,
      'split_evidence':splits,'pretraining_uses_affinity_labels':pre_protocol.get('uses_affinity_labels'),
      'train_py_sha256':hashlib.sha256((r.parents[1]/'train.py').read_bytes()).hexdigest()}))
'''

def utcnow():
    return datetime.now(timezone.utc).isoformat()

def save_json(path, obj):
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    tmp.replace(path)

def clean(obj):
    if isinstance(obj, float) and not math.isfinite(obj): return 'NONFINITE:'+str(obj)
    if isinstance(obj, list): return [clean(x) for x in obj]
    if isinstance(obj, dict): return {k:clean(v) for k,v in obj.items()}
    return obj

def run():
    previous = {}
    p = BASE/'最新检查.json'
    if p.exists(): previous = json.loads(p.read_text())
    result = {'checked_utc':utcnow(), 'fresh_remote_verification':False, 'risks':[]}
    risks = result['risks']
    def risk(code, level, message):
        risks.append({'code':code,'level':level,'message':message})
    try:
        cfg = json.loads((RUN/'实验配置.json').read_text())
        result['run_id'] = cfg['run_id']
        cmd = 'python3 -B -c '+shlex.quote(PROBE)+' '+shlex.quote(cfg['remote_run'])
        call = subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10',
                               '-o','StrictHostKeyChecking=yes',cfg['remote_host'],cmd],
                              capture_output=True,text=True,timeout=55,check=True)
        observed = json.loads(call.stdout)
        result.update(fresh_remote_verification=True, observation=clean(observed))
        local_train = PROJECT/'实验任务/01_代码交付与本地验证/rnaprotein/train.py'
        result['reviewed_train_code_matches_remote'] = hashlib.sha256(local_train.read_bytes()).hexdigest() == observed['train_py_sha256']
        if not result['reviewed_train_code_matches_remote']:
            risk('code_changed','needs_review','Remote train.py differs from the reviewed local source; review current code before interpreting behavior')
        s = observed['status']
        state = s.get('state')
        steps = s.get('steps') or []
        current = steps[-1] if steps else {}
        remote_now = datetime.fromisoformat(observed['remote_checked_utc'])
        age = (remote_now-datetime.fromisoformat(s['updated'])).total_seconds()
        result.update(state=state, active_step=s.get('active_step'), progress=current.get('progress',{}),
                      status_age_seconds=round(age,1))
        checks = {'run_id':cfg['run_id'], 'seed':cfg['seed'], 'gpu_uuid':cfg['gpu_uuid'],
                  'pretrain_epochs_per_stage':cfg['pretrain']['epochs_each'],
                  'downstream_epochs_per_fold':cfg['downstream']['epochs_each'],
                  'downstream_patience':cfg['downstream']['patience'], 'datasets':cfg['downstream']['datasets']}
        drift = {k:{'expected':v,'observed':s.get(k)} for k,v in checks.items() if s.get(k)!=v}
        if drift: risk('configuration_changed','needs_review',str(drift))
        if state == 'failed': risk('run_failed','urgent',s.get('error','Training controller reports failure'))
        if state == 'training':
            if age > 180: risk('status_stale','needs_review',f'Controller status is {age:.0f}s old; normally refreshed every 10s')
            proc = observed['training_process']
            if not proc['matches_run']: risk('process_unverified','needs_review','Current training PID does not match this run; recheck stage transition')
        elif state == 'waiting_for_gpu':
            risk('waiting_gpu','attention','Waiting for target GPU; do not start another copy')
        elif state == 'auditing' and age > 1800:
            risk('audit_long','needs_review','Audit has no controller update for over 30 minutes; inspect audit log before calling it stalled')
        if current.get('other_gpu_processes'):
            risk('shared_gpu','attention','Additional processes were observed on the target GPU; review resource competition')
        disk = observed['disk']
        if disk['free_bytes'] < 5*1024**3 or disk['free_bytes']/disk['total_bytes'] < .05:
            risk('disk_headroom','needs_review','Filesystem has less than 5 GiB or 5 percent free; compare with remaining output needs')
        for stage,part in observed['pretrain'].items():
            if not part['all_finite']: risk('nonfinite_pretrain','urgent',stage+' contains a nonfinite value')
            if not part['all_structures_310']: risk('sample_count','needs_review',stage+' does not consistently report 310 structures')
        for dataset,part in observed['downstream'].items():
            for fold,hist in part['folds'].items():
                if not hist['all_finite']: risk('nonfinite_downstream','urgent',dataset+' fold '+fold+' contains a nonfinite value')
        if observed['read_errors']: risk('partial_read','attention','Some live records could not be read; inspect read_errors')
        if observed['gpu'].get('returncode') != 0: risk('gpu_unverified','attention','GPU snapshot unavailable')
        log = observed['logs'].get(s.get('active_step'),{})
        signature = [cfg['run_id'],state,s.get('active_step'),current.get('pid'),current.get('progress'),log.get('bytes')]
        result['progress_signature'] = signature
        unchanged = previous.get('progress_signature') == signature
        result['progress_unchanged_since'] = previous.get('progress_unchanged_since',result['checked_utc']) if unchanged else result['checked_utc']
        duration = (datetime.fromisoformat(result['checked_utc'])-datetime.fromisoformat(result['progress_unchanged_since'])).total_seconds()
        if state == 'training' and duration > 900:
            risk('progress_unchanged','needs_review','No epoch/log-size change for over 15 minutes; inspect before diagnosing a hang')
        sync = RUN/'同步核验.json'
        result['executor_local_sync_verification'] = json.loads(sync.read_text()) if sync.exists() else None
        result['completion_candidate'] = bool(state == 'complete' and (observed.get('audit') or {}).get('all_checks_passed')
                   and (result['executor_local_sync_verification'] or {}).get('all_sha256_match'))
    except Exception as exc:
        result['error'] = str(exc)[:2000]
        risk('monitor_read_failed','needs_review','Fresh remote verification failed; previous observations are not current evidence')
        if isinstance(exc,subprocess.CalledProcessError): result['error_detail'] = (exc.stderr or '')[:1500]
    result = clean(result)
    save_json(BASE/'最新检查.json',result)
    compact = {k:v for k,v in result.items() if k not in ('observation','progress_signature')}
    with (BASE/'检查历史.jsonl').open('a') as f: f.write(json.dumps(compact,ensure_ascii=False,allow_nan=False)+'\n')
    print(json.dumps(compact,ensure_ascii=False,indent=2))
    return 0 if result['fresh_remote_verification'] else 1

if __name__ == '__main__':
    raise SystemExit(run())
