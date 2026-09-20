from pathlib import Path, PurePosixPath
import datetime
import hashlib
import json
import shlex
import subprocess
import zipfile

RUN = Path(__file__).resolve().parent.parent
PROJECT = RUN.parent.parent
DEST = RUN/'结果'
REMOTE = '/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919/full_runs/20260919_seed42_pre100_down200'
SESSION = 'rnvp_full_20260919_s42'
MONITOR = PROJECT/'对实验任务的监测/正式训练_20260919'
MONITOR.mkdir(parents=True,exist_ok=True)
checked = datetime.datetime.now(datetime.timezone.utc).isoformat()

probe = '''
from pathlib import Path
import json,subprocess,os,datetime
r=Path(%r)
s=json.loads((r/'status.json').read_text())
tmux=subprocess.run(['tmux','has-session','-t',%r],capture_output=True)
pid=(s.get('steps') or [{}])[-1].get('pid')
alive=False
if pid:
 try:os.kill(pid,0);alive=True
 except ProcessLookupError:pass
gpu=subprocess.check_output(['nvidia-smi','-i',s['gpu_uuid'],
 '--query-gpu=index,name,memory.used,memory.total,utilization.gpu','--format=csv,noheader'],text=True).strip()
print(json.dumps({'status':s,'remote_checked':datetime.datetime.now().astimezone().isoformat(),
 'tmux_session_alive':tmux.returncode==0,'last_training_pid_alive':alive,'gpu_snapshot':gpu}))
''' % (REMOTE, SESSION)
try:
    result = subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10','lige',
                             'python3 -c '+shlex.quote(probe)], capture_output=True,text=True,
                            check=True,timeout=45)
    observed = json.loads(result.stdout)
    observed['local_checked_utc'] = checked
    state = observed['status']['state']
    args = ['rsync','-az','--safe-links','--partial','--delay-updates','--timeout=60',
            '--exclude=.run.lock','--exclude=*.tmp','--exclude=__pycache__',
            '-e','ssh -o BatchMode=yes -o ConnectTimeout=10']
    if state != 'complete':
        args += ['--exclude=*.pt']
    args += ['lige:'+REMOTE+'/',str(DEST)+'/']
    subprocess.run(args,check=True,timeout=600,capture_output=True,text=True)
except Exception as exc:
    failure = {'checked_utc':checked,'fresh_remote_verification_succeeded':False,'error':str(exc)}
    (MONITOR/'最近同步异常.json').write_text(json.dumps(failure,ensure_ascii=False,indent=2))
    raise

s = observed['status']
age = (datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(s['updated'])).total_seconds()
observed['status_age_seconds'] = round(age,1)
observed['needs_attention'] = state == 'failed' or (state in ['training','waiting_for_gpu','auditing'] and (not observed['tmux_session_alive'] or age > 180))
if state == 'waiting_for_gpu':
    observed['waiting_for_gpu'] = True
(MONITOR/'最新核查.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2))
(RUN/'运行状态.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2))

labels = {'preflight':'启动检查','training':'训练中','waiting_for_gpu':'等待5号GPU空闲',
          'auditing':'训练结束，核验结果中','complete':'训练和服务器核验完成','failed':'出现异常，需处理'}
lines = ['# 当前实验进度','',f"状态：**{labels.get(state,state)}**",'',
         f"- 本次核查：{observed['remote_checked']}（服务器时区）。",
         f"- 启动时间：{s['started']}。",
         '- 目标：三个码本各100轮；PRA201、PRA310各5折，每折200轮；种子42。',
         f"- GPU实测：`{observed['gpu_snapshot']}`。",
         f"- 服务器后台会话存在：{observed['tmux_session_alive']}。",
         f"- 控制记录更新时间距本次核查约{age:.0f}秒。",'', '## 阶段进展','']
for step in s['steps']:
    done = step.get('returncode') == 0
    lines.append(f"- `{step['name']}`：{'已成功结束' if done else '执行中或待核实'}；最近记录：`{json.dumps(step.get('progress',{}),ensure_ascii=False)}`。")
    if 'seconds' in step:
        lines.append(f"  耗时 {step['seconds']:.1f} 秒；采样最高显存 {step['sampled_peak_process_mib']} MiB。")
if state != 'complete':
    lines += ['', '尚未形成经完整核验的正式结果。训练期间仅同步日志和统计，最终模型权重将在全部完成后同步。']
if observed['needs_attention']:
    lines += ['', '## 需要处理','',s.get('error','进程或状态新鲜度检查异常，不能据此认定训练正常。')]
    (RUN/'异常记录.md').write_text('\n'.join(lines)+'\n')

if state == 'complete':
    audit = json.loads((DEST/'full_training_audit.json').read_text())
    assert audit['all_checks_passed'] is True
    manifest = json.loads((DEST/'result_files_sha256.json').read_text())
    mismatches = []
    for name,digest in manifest.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Invalid result manifest path')
        path = DEST.joinpath(*relative.parts)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            mismatches.append(name)
    if mismatches:
        raise RuntimeError('Downloaded result hash mismatch: '+repr(mismatches))
    observed['all_result_files_synced_and_verified'] = True
    observed['verified_result_files'] = len(manifest)
    (RUN/'同步核验.json').write_text(json.dumps({'checked_utc':checked,'files':len(manifest),
                                              'all_sha256_match':True},ensure_ascii=False,indent=2))
    report = ['# 正式训练结果报告：码本100轮、下游200轮','',
              f"服务器运行：{s['started']} 至 {s['finished']}。",
              '随机种子42；物理5号RTX4090D；原有dassl环境；没有修改模型代码。',
              '按相同随机初始化重新训练，不是从初测权重恢复优化器。三个码本各100轮，下游两套数据各5折且每折200轮。',
              '', '## 五折结果','',
              '以下为各折按最佳验证PCC选择同一模型后的四项指标均值±总体标准差。',
              '', '| 数据集 | PCC ↑ | SCC ↑ | RMSE ↓ | MAE ↓ |','|---|---:|---:|---:|---:|']
    for dataset in ['pra201','pra310']:
        row = audit['summary'][dataset]
        report.append('| '+dataset.upper()+' | '+' | '.join(f"{row[k]['mean']:.4f} ± {row[k]['std']:.4f}" for k in ['pcc','scc','rmse','mae'])+' |')
    report += ['', '## 三阶段码本','', '| 阶段 | 第1轮重建损失 | 第100轮重建损失 | 活跃码/256 | perplexity | 累计重置 |',
               '|---|---:|---:|---:|---:|---:|']
    for stage,part in audit['pretrain_stages'].items():
        a,b = part['first'],part['last']
        report.append(f"| {stage} | {a['reconstruction_loss']:.6f} | {b['reconstruction_loss']:.6f} | {b['active_codes']}/256 | {b['perplexity']:.2f} | {part['total_dead_resets']} |")
    report += ['', '## 完成与文件核验','',
               '- 全部300个预训练阶段epoch覆盖310个结构；全部10折各完成200个epoch。',
               '- 固定随机编码器在预训练后保持不变，三个码本得到更新；10个下游模型的码本保持不变，编码器有更新。',
               '- 模型参数与训练/验证损失有限；原项目345个既有文件和42个交付文件未变化。',
               f'- 本地同步的{len(manifest)}个结果文件SHA-256全部与服务器一致，包含模型权重。',
               '', '## 解释边界','',
               '划分没有独立test，沿用验证集选模型并报告分数的方式。全PRA310无标签预训练会看到与下游评估重叠的结构，不能称作完全独立测试。',
               '本轮未做Optuna搜索，未增加同预算随机码本对照；训练轮数增加不保证优于已有基线，不能单独将变化归因于码本预训练。',
               '', '所有原始结果在本目录的`结果/`中。预训练权重为`pretrain_all310_100ep/pretrained_codebooks.pt`；下游权重为两套数据目录各自`fold_0`至`fold_4`中的`best_model.pt`。',
               '详细逐折历史、预测、数据指纹、命令及冻结核验见对应结果文件。']
    (RUN/'正式训练结果报告.md').write_text('\n'.join(report)+'\n')
    lines += ['', f'本地已同步并核验{len(manifest)}个结果文件，包含最终模型权重。',
              '[打开正式训练结果报告](正式训练结果报告.md)']
    (RUN/'当前进度.md').write_text('\n'.join(lines)+'\n')
    (MONITOR/'最新核查.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2))
    (RUN/'运行状态.json').write_text(json.dumps(observed,ensure_ascii=False,indent=2))
    archive = RUN/'正式训练报告与证据.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(RUN.rglob('*')):
            if path.is_file() and path != archive and path.suffix not in ['.pt','.zip','.png'] and '__pycache__' not in path.parts:
                z.write(path,path.relative_to(RUN))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
(RUN/'当前进度.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'state':state,'remote_checked':observed['remote_checked'],
                  'needs_attention':observed['needs_attention'],
                  'active_step':s.get('active_step'),
                  'progress':s['steps'][-1].get('progress',{}) if s['steps'] else {},
                  'all_result_files_synced_and_verified':observed.get('all_result_files_synced_and_verified',False)},
                 ensure_ascii=False,indent=2))
