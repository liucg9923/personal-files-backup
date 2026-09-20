from pathlib import Path
from argparse import Namespace
import hashlib
import json
import math
import sys
import torch

ROOT = Path('/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919')
OUT = Path(__file__).resolve().parent
status = json.loads((OUT/'status.json').read_text())
assert status['state'] == 'auditing'
assert len(status['steps']) == 3 and all(s['returncode'] == 0 for s in status['steps'])
ck = torch.load(OUT/'pretrain_all310_100ep/pretrained_codebooks.pt', map_location='cpu', weights_only=True)
assert ck['protocol']['uses_affinity_labels'] is False
assert ck['protocol']['encoder_initialization'] == 'fixed_random_backbone'
assert len(set(ck['protocol']['structure_ids'])) == 310
assert ck['completed_stages'] == ['protein', 'rna', 'complex']
assert ck['frozen_backbone_verified'] is True
assert ck['pretrain_args']['epochs'] == 100 and ck['pretrain_args']['seed'] == 42
sys.path.insert(0, str(ROOT))
from model import PRAHierarchicalJointRegressor
torch.manual_seed(42)
initial = PRAHierarchicalJointRegressor(Namespace(**ck['model_args']))
assert all(torch.equal(value, initial.state_dict()[name])
           for name, value in ck['backbone_state'].items() if '_vq.' not in name)
assert all(torch.isfinite(value).all() for value in ck['backbone_state'].values())
assert all(not torch.equal(ck['backbone_state'][s+'_vq.codebook'], initial.state_dict()[s+'_vq.codebook'])
           for s in ['protein', 'rna', 'complex'])
history = [json.loads(line) for line in (OUT/'pretrain_all310_100ep/history.jsonl').read_text().splitlines()]
assert len(history) == 300
assert all(row['structures_seen'] == 310 and math.isfinite(row['loss']) for row in history)
report = {'run_id':OUT.name, 'pretrain_protocol':ck['protocol'], 'pretrain_epochs_verified':300,
          'fixed_initialization_reproduced_from_seed_42':True, 'pretrain_stages':{},
          'fold_checks':{}, 'summary':{}, 'all_checks_passed':False}
for stage in ['protein', 'rna', 'complex']:
    rows = [row for row in history if row['stage'] == stage]
    assert [row['epoch'] for row in rows] == list(range(1,101))
    report['pretrain_stages'][stage] = {'first':rows[0], 'last':rows[-1],
                                      'total_dead_resets':sum(row['dead_codes_reset'] for row in rows)}

for dataset in ['pra201', 'pra310']:
    run = OUT/f'{dataset}_5fold_200ep_amp'
    summary = json.loads((run/'summary.json').read_text())
    args = summary['protocol']['train_args']
    assert args['seed'] == 42 and args['amp'] is True and args['epochs'] == 200
    assert args['patience'] == 201 and args['folds'] == list(range(5))
    assert all(len(summary[k]['values']) == 5 and all(math.isfinite(x) for x in summary[k]['values'])
               for k in ['pcc','scc','rmse','mae'])
    report['summary'][dataset] = {key:summary[key] for key in ['pcc','scc','rmse','mae','oof_concatenated']}
    checks = []
    for fold in range(5):
        trained = torch.load(run/f'fold_{fold}/best_model.pt', map_location='cpu', weights_only=True)
        hist = json.loads((run/f'fold_{fold}/history.json').read_text())
        assert [row['epoch'] for row in hist] == list(range(1,201))
        assert all(math.isfinite(row[part]['loss']) for row in hist for part in ['train','val'])
        unchanged = {name:torch.equal(value,trained['model'][name])
                     for name,value in ck['backbone_state'].items() if '_vq.codebook' in name}
        assert len(unchanged) == 3 and all(unchanged.values())
        assert all(torch.isfinite(t).all() for t in trained['model'].values())
        changed = {prefix:sum(not torch.equal(value,trained['model'][name])
                              for name,value in ck['backbone_state'].items() if name.startswith(prefix+'.'))
                   for prefix in ['protein_encoder','rna_encoder','joint_ga','joint_input_projection']}
        assert all(value > 0 for value in changed.values())
        checks.append({'fold':fold, 'epochs':len(hist), 'best_epoch':trained['best_epoch'],
                       'codebooks_bitwise_equal':unchanged, 'changed_tensor_counts':changed,
                       'all_checkpoint_tensors_finite':True})
    report['fold_checks'][dataset] = checks

baseline = json.loads((OUT/'source_baseline.json').read_text())
after = {name:hashlib.sha256((ROOT.parent/name).read_bytes()).hexdigest() for name in baseline}
(OUT/'source_after_training.json').write_text(json.dumps(after,indent=2))
report['original_files_checked'] = len(baseline)
report['original_changed_files'] = [name for name,sha in baseline.items() if after[name] != sha]
delivered = json.loads((OUT/'delivered_files.json').read_text())
report['delivered_code_changed_files'] = [name for name,sha in delivered.items()
                                         if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != sha]
assert not report['original_changed_files'] and not report['delivered_code_changed_files']
report['all_checks_passed'] = True
(OUT/'full_training_audit.json').write_text(json.dumps(report,indent=2))
lines = ['# 正式训练结果：预训练每阶段100轮，下游每折200轮', '',
         '随机种子42。全PRA310结构预训练，固定随机初始化编码器；下游冻结三个码本并训练编码器。', '',
         '| 数据集 | PCC ↑ | SCC ↑ | RMSE ↓ | MAE ↓ |', '|---|---:|---:|---:|---:|']
for dataset in ['pra201','pra310']:
    row = report['summary'][dataset]
    lines.append('| '+dataset.upper()+' | '+' | '.join(
        f"{row[k]['mean']:.4f} ± {row[k]['std']:.4f}" for k in ['pcc','scc','rmse','mae'])+' |')
lines += ['', '以上是五折均值与总体标准差。每折按最佳验证PCC选择同一checkpoint后计算四项指标。',
          '划分没有独立test，沿用原脚本的验证集选择及报告方式；全部PRA310的无标签预训练与下游评估结构重叠。',
          '300个预训练阶段epoch及10折×200轮下游训练均核验完成。码本冻结、编码器更新和模型参数有限性核验通过。',
          f"原项目与数据的{len(baseline)}个既有文件及42个交付文件哈希均未变化。", '',
          '完整证据见 full_training_audit.json、status.json、各阶段日志和结果目录。']
(OUT/'SERVER_RESULT_SUMMARY.md').write_text('\n'.join(lines)+'\n')
manifest = {}
for directory in ['pretrain_all310_100ep','pra201_5fold_200ep_amp','pra310_5fold_200ep_amp']:
    for path in sorted((OUT/directory).rglob('*')):
        if path.is_file():
            manifest[str(path.relative_to(OUT))] = hashlib.sha256(path.read_bytes()).hexdigest()
(OUT/'result_files_sha256.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps({'audit':'passed','pretrain_stage_epochs':300,'downstream_fold_epochs':2000,
                  'original_files_checked':len(baseline),'result_files':len(manifest)},indent=2),flush=True)
