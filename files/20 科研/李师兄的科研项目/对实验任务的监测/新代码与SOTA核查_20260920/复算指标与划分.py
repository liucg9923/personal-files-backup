from pathlib import Path
import csv,json,hashlib
import numpy as np
from scipy.stats import rankdata
ROOT=Path(__file__).resolve().parent
SNAP=ROOT/'服务器只读快照'

def metrics(y,p):
 y=np.asarray(y,dtype=float);p=np.asarray(p,dtype=float)
 return {'pcc':float(np.corrcoef(y,p)[0,1]),'scc':float(np.corrcoef(rankdata(y),rankdata(p))[0,1]),'rmse':float(np.sqrt(np.mean((y-p)**2))),'mae':float(np.mean(np.abs(y-p)))}

specs=[('截图对应PRA201','PRA201','vq_single_PRA201_20260919_223608_2928221/finetune'),('后续500轮PRA201','PRA201','vq_final_20260920_000141_3293498/PRA201/finetune'),('后续500轮PRA310','PRA310','vq_final_20260920_000141_3293498/PRA310/finetune')]
base={'PRA201':{'pcc':.569,'scc':.587,'rmse':1.339,'mae':1.059},'PRA310':{'pcc':.580,'scc':.589,'rmse':1.391,'mae':1.129}}
res=[]
for label,ds,rel in specs:
 run=SNAP/'runs'/rel
 summary=json.loads((run/'summary.json').read_text())
 with (SNAP/'PRA310/splits'/f'{ds}.csv').open() as f: rows=list(csv.DictReader(f))
 labelkey=next(k for k in rows[0] if 'kcal' in k)
 folds=[]
 for k in range(5):
  fd=run/f'fold_{k}';z=np.load(fd/'test_predictions.npz',allow_pickle=True)
  ids=[str(x) for x in z['pdb']];expected=[r for r in rows if r[f'fold_{k}'].strip().lower()=='val']
  expected_ids=[r['PDB'].strip() for r in expected]
  y=np.asarray(z['y_true'],float);p=np.asarray(z['y_pred'],float)
  met=metrics(y,p);saved=json.loads((fd/'test_metrics.json').read_text());hist=json.loads((fd/'history.json').read_text())
  best=max(hist,key=lambda h:h['val']['pcc'])
  expected_y=np.array([float(r[labelkey]) for r in expected],dtype=np.float32).astype(float)
  check={'ids_equal_val':ids==expected_ids,'labels_equal_float32_csv':bool(np.array_equal(y,expected_y)),'all_finite':bool(np.isfinite(y).all() and np.isfinite(p).all()),'test_rows_in_csv':sum(r[f'fold_{k}'].strip().lower()=='test' for r in rows),'max_metric_error':max(abs(met[m]-saved[m]) for m in met),'reported_equals_best_val_max_error':max(abs(met[m]-best['val'][m]) for m in met)}
  folds.append({'fold':k,'n':len(y),'epochs_run':len(hist),'best_epoch':best['epoch'],'metrics':met,'checks':check})
 means={m:float(np.mean([f['metrics'][m] for f in folds])) for m in base[ds]}
 stds={m:float(np.std([f['metrics'][m] for f in folds])) for m in base[ds]}
 z=np.load(run/'oof_predictions.npz',allow_pickle=True);oof=metrics(z['y_true'],z['y_pred'])
 oofcheck={'n':len(z['y_true']),'unique_ids':len(set(str(x) for x in z['pdb'])),'ids_equal_all_csv':set(str(x) for x in z['pdb'])==set(r['PDB'].strip() for r in rows),'max_saved_oof_error':max(abs(oof[m]-summary['oof_concatenated'][m]) for m in oof)}
 prepath=run.parent/'pretrain';history=[json.loads(l) for l in (prepath/'history.jsonl').read_text().splitlines() if l.strip()]
 config=json.loads((prepath/'config.json').read_text());pre={'epochs_records':len(history),'first_epoch':history[0].get('epoch'),'last_epoch':history[-1].get('epoch'),'args':config.get('args'),'first_record':history[0],'last_record':history[-1]}
 proto=summary['protocol'];preids=proto['pretraining']['structure_ids']
 res.append({'label':label,'dataset':ds,'run':rel,'folds':folds,'mean':means,'std':stds,'summary_max_error':max(abs(means[m]-summary[m]['mean']) for m in means),'baseline':base[ds],'improved_vs_baseline':{m:(means[m]>base[ds][m] if m in ['pcc','scc'] else means[m]<base[ds][m]) for m in means},'oof':oof,'oof_checks':oofcheck,'pretraining':pre,'pretrain_structure_count':len(preids),'eval_structure_overlap_with_pretrain':len(set(preids)&set(r['PDB'].strip() for r in rows)),'train_args':proto['train_args']})
(ROOT/'指标与划分独立复算.json').write_text(json.dumps(res,ensure_ascii=False,indent=2))
for r in res:
 print(json.dumps({k:r[k] for k in ['label','mean','std','summary_max_error','improved_vs_baseline','oof','oof_checks','pretrain_structure_count','eval_structure_overlap_with_pretrain']},ensure_ascii=False))
 print('epochs',[f['epochs_run'] for f in r['folds']],'best',[f['best_epoch'] for f in r['folds']],'pretrain',r['pretraining']['epochs_records'])
 print('checks',[f['checks'] for f in r['folds']])
