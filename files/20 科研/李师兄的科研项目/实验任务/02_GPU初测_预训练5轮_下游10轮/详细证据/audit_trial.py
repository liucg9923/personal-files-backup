from pathlib import Path
import json,hashlib,sys
import torch
ROOT=Path('/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919')
OUT=ROOT/'validation_runs'
status=json.loads((OUT/'initial_trial_status.json').read_text())
assert status.get('result')=='passed',status
ck=torch.load(OUT/'pretrain_all310_5ep/pretrained_codebooks.pt',map_location='cpu',weights_only=True)
assert ck['protocol']['uses_affinity_labels'] is False
assert len(ck['protocol']['structure_ids'])==310
assert ck['completed_stages']==['protein','rna','complex']
assert ck['frozen_backbone_verified'] is True
sys.path.insert(0,str(ROOT))
from argparse import Namespace
from model import PRAHierarchicalJointRegressor
torch.manual_seed(42)
initial=PRAHierarchicalJointRegressor(Namespace(**ck['model_args']))
assert all(torch.equal(value,initial.state_dict()[name]) for name,value in ck['backbone_state'].items() if '_vq.' not in name)
assert all(not torch.equal(ck['backbone_state'][stage+'_vq.codebook'],initial.state_dict()[stage+'_vq.codebook']) for stage in ['protein','rna','complex'])
history=[json.loads(l) for l in (OUT/'pretrain_all310_5ep/history.jsonl').read_text().splitlines()]
assert len(history)==15 and all(r['structures_seen']==310 for r in history)
assert all(r['loss']==r['loss'] and abs(r['loss'])<1e8 for r in history)
report={'status':status,'pretrain_protocol':ck['protocol'],'pretrain_last_epochs':{},'fold_checks':{},'summary':{},'code_delivery_unchanged':True,'fixed_initialization_reproduced_from_seed_42':True}
for stage in ['protein','rna','complex']:
 rows=[r for r in history if r['stage']==stage]
 report['pretrain_last_epochs'][stage]={'first':rows[0],'last':rows[-1],'total_dead_resets':sum(r['dead_codes_reset'] for r in rows)}
for dataset in ['pra201','pra310']:
 run=OUT/f'{dataset}_5fold_10ep_amp'
 summary=json.loads((run/'summary.json').read_text())
 assert summary['protocol']['train_args']['seed']==42
 assert summary['protocol']['train_args']['amp'] is True
 assert len(summary['pcc']['values'])==5
 report['summary'][dataset]={key:summary[key] for key in ('pcc','scc','rmse','mae','oof_concatenated')}
 checks=[]
 for fold in range(5):
  trained=torch.load(run/f'fold_{fold}/best_model.pt',map_location='cpu',weights_only=True)
  hist=json.loads((run/f'fold_{fold}/history.json').read_text())
  unchanged={name:torch.equal(value,trained['model'][name]) for name,value in ck['backbone_state'].items() if '_vq.codebook' in name}
  assert len(unchanged)==3 and all(unchanged.values())
  assert all(torch.isfinite(t).all() for t in trained['model'].values())
  changed={prefix:sum(not torch.equal(value,trained['model'][name]) for name,value in ck['backbone_state'].items() if name.startswith(prefix+'.')) for prefix in ['protein_encoder','rna_encoder','joint_ga','joint_input_projection']}
  assert all(v>0 for v in changed.values())
  assert len(hist)==10
  checks.append({'fold':fold,'epochs':len(hist),'best_epoch':trained['best_epoch'],'codebooks_bitwise_equal':unchanged,'changed_tensor_counts':changed,'all_checkpoint_tensors_finite':True})
 report['fold_checks'][dataset]=checks
manifest=json.loads((OUT/'delivered_files.json').read_text())
for path,sha in manifest.items():
 if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=sha:
  report['code_delivery_unchanged']=False
assert report['code_delivery_unchanged']
(OUT/'gpu_trial_audit.json').write_text(json.dumps(report,indent=2))
print(json.dumps({'result':'audit_passed','data_structures':310,'pretrain_epochs_verified':15,'downstream_folds_verified':10,'code_delivery_unchanged':True,'fixed_initialization_reproduced_from_seed_42':True},indent=2))
