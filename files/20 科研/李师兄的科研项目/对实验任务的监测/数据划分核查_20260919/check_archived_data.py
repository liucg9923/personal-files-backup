"""Read-only check of preserved data and the completed formal training outputs.
Remote source reads timed out in this check; this script never claims live state.
"""
from pathlib import Path
from datetime import datetime, timezone
import csv, json, hashlib, collections, math
import numpy as np

OUT=Path(__file__).resolve().parent
PROJECT=OUT.parent.parent
RUN=PROJECT/'实验任务/03_正式训练_20260919_预训练100轮_下游200轮'
DATA=Path('/Users/liucg/Downloads/个人/科研相关/rnaprotein_vq_restore_20260918/PRA310')
before=json.loads((RUN/'输入核验/source_baseline.json').read_text())
after=json.loads((RUN/'结果/source_after_training.json').read_text())
proof={'checked_utc':datetime.now(timezone.utc).isoformat(),
       'live_remote_check':{'verified':False,'attempts':2,'reason':'SSH connection to lige timed out on both attempts'},
       'scope':'Archived CSV files and structure tensors matched to formal-run hashes; not current remote filesystem state',
       'datasets':{}}
allrows={}
for ds in ('PRA201','PRA310'):
    p=DATA/'splits'/f'{ds}.csv'
    with p.open(newline='') as f:
        reader=csv.DictReader(f);rows=list(reader);cols=reader.fieldnames
    allrows[ds]=rows
    lab='△G(kcal/mol)'
    ids=[r['PDB'].strip() for r in rows]
    labels=[float(r[lab]) for r in rows]
    key=f'PRA310/splits/{ds}.csv'
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    counts=[dict(collections.Counter(r[f'fold_{k}'].strip().lower() for r in rows)) for k in range(5)]
    sample_roles=dict(collections.Counter(sum(r[f'fold_{k}'].strip().lower()=='val' for k in range(5)) for r in rows))
    malformed=[i+2 for i,r in enumerate(rows) if None in r or any(v is None for v in r.values())]
    duplicates=[k for k,v in collections.Counter(ids).items() if v>1]
    checks=[];mapping={r['PDB']:r for r in rows}
    for k in range(5):
        with np.load(RUN/'结果'/f'{ds.lower()}_5fold_200ep_amp'/f'fold_{k}'/'test_predictions.npz',allow_pickle=True) as z:
            pred_ids=[str(x) for x in z['pdb']]
            expected=[r['PDB'] for r in rows if r[f'fold_{k}']=='val']
            expected_y=np.array([float(mapping[i][lab]) for i in pred_ids],dtype=np.float32)
            checks.append({'fold':k,'eval_ids_match_val_in_order':pred_ids==expected,
                           'eval_y_matches_csv_float32':bool(np.array_equal(z['y_true'],expected_y))})
    assert digest==before[key]==after[key]
    assert not duplicates and not malformed
    assert len(rows)==int(ds[3:]) and sample_roles=={1:len(rows)}
    assert all(math.isfinite(v) for v in labels)
    assert all(set(c)=={'train','val'} for c in counts)
    assert all(c['eval_ids_match_val_in_order'] and c['eval_y_matches_csv_float32'] for c in checks)
    proof['datasets'][ds]={'rows':len(rows),'columns':cols,'sha256':digest,
        'hash_matches_formal_run_before_and_after':True,'duplicate_pdbs':duplicates,
        'malformed_rows':malformed,'labels_finite':True,'label_range':[min(labels),max(labels)],
        'empty_cells_by_column':{c:sum(not str(r[c] or '').strip() for r in rows) for c in cols},
        'fold_counts':counts,'validation_occurrences_per_sample':sample_roles,
        'prediction_alignment':checks,
        'example':{c:rows[0][c] for c in ['PDB',lab]+[f'fold_{k}' for k in range(5)]}}

missing=[];changed=[]
for row in allrows['PRA310']:
    pid=row['PDB'];key=f'PRA310/dual3d_interface256_rich/{pid}.pt'
    p=DATA/'dual3d_interface256_rich'/f'{pid}.pt'
    if not p.is_file():missing.append(pid);continue
    if hashlib.sha256(p.read_bytes()).hexdigest()!=before.get(key) or before.get(key)!=after.get(key):changed.append(pid)
assert not missing and not changed
a={r['PDB']:r for r in allrows['PRA201']};b={r['PDB']:r for r in allrows['PRA310']}
assert set(a).issubset(b)
assert all(float(a[i]['△G(kcal/mol)'])==float(b[i]['△G(kcal/mol)']) for i in a)
proof['features']={'checked_files':310,'missing':missing,'hash_mismatches':changed}
proof['cross_dataset']={'PRA201_ids_subset_of_PRA310':True,'matching_labels_for_201_shared_ids':True}
proof['not_checked']=['Scientific correctness of each experimentally measured affinity against original papers',
                      'Homology or sequence-similarity leakage between folds',
                      'Current remote files after the archived formal-run verification']
(OUT/'核查结果.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n')

lines=['# 数据与五折划分核查','',
       '本次两次SSH连接均超时，因此没有取得当前远程文件。本核查基于本地保留副本，并逐文件比对正式训练前后的服务器SHA-256清单。','',
       '## 已确认','',
       '- PRA201.csv有201条、PRA310.csv有310条，每条对应一个唯一PDB ID；14列，CSV字段对齐，无空字段或非有限亲和力标签。',
       '- 两份CSV的哈希与正式训练前后清单完全相同；310份处理后的结构特征也全部存在且哈希相同。',
       '- 每个样本恰好在一折标为val，其余四折标为train；每一折均无独立test标记。',
       '- 十折保存的test_predictions.npz，其ID及顺序就是该折val，真实标签等于CSV转换为float32后的值。',
       '- PRA201的201个ID均包含于PRA310，共享样本亲和力标签一致。','',
       '| 数据集 | 折 | train | val | test |','|---|---:|---:|---:|---:|']
for ds,d in proof['datasets'].items():
    for k,c in enumerate(d['fold_counts']):lines.append(f"| {ds} | {k} | {c['train']} | {c['val']} | {c.get('test',0)} |")
lines += ['', '截图里的连续train/val值对应fold_0到fold_4五列，不是同一轮把一个样本同时分入训练和验证。分折样本量不完全相等本身不能证明划分错误，本次未验证其分组生成规则。',
          '', '数据用于已有五折train/val流程没有发现取错文件、CSV损坏、PDB重复或标签错位；但不满足独立train/val/test三分评估的要求。',
          '', '独立test取决于实际用途和隔离，不是把val字符串改成test：目前同一批val既选择最佳epoch又报告成绩。',
          '', '## 尚未证明','',
          '没有逐条回查原始论文的实验亲和力，也没有重新做跨折序列同源性审计；不能据此宣布所有生物学数据及划分协议都绝对正确。服务器此刻是否有改动仍待连通后核查。',
          '', '精确结果见核查结果.json；可复核代码见数据核查.ipynb和check_archived_data.py。没有修改服务器、原CSV、模型代码或原训练归档。','']
(OUT/'核查说明.md').write_text('\n'.join(lines))
source=Path(__file__).read_text()
nb={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'}},
    'cells':[{'cell_type':'markdown','metadata':{},'source':['# 本轮数据只读核查\n','以下代码只读取原数据及正式训练产物，核查输出写入本核查目录。远程连接超时，不声称核实了当前服务器状态。\n']},
             {'cell_type':'code','execution_count':1,'metadata':{},'source':[f"__file__ = {str(Path(__file__))!r}\n",source],
              'outputs':[{'output_type':'display_data','metadata':{},'data':{'application/json':proof}}]}]}
(OUT/'数据核查.ipynb').write_text(json.dumps(nb,ensure_ascii=False,indent=2)+'\n')
receipt_rows=[{'dataset':ds,'fold':k,'train':c['train'],'val':c['val'],'test':c.get('test',0)} for ds,d in proof['datasets'].items() for k,c in enumerate(d['fold_counts'])]
receipt={'schemaVersion':1,'items':[{'id':'fold-data-check','title':'本轮使用的数据与五折划分是否一致',
 'queries':[{'id':'archived-fold-check','source':{'label':'正式训练数据及归档核查',
 'files':[{'label':x} for x in ['PRA201.csv','PRA310.csv','source_baseline.json','source_after_training.json','test_predictions.npz']],
 'caveats':['本次SSH两次连接超时。结果来自与训练前后服务器哈希匹配的本地副本，不能证明服务器此刻没有改动。','没有逐条回查实验标签的原始论文或验证跨折序列同源性。'],
 'evidenceFlow':[{'kind':'validation','title':'文件与预测核对','detail':'两份CSV及310份结构特征匹配正式训练前后哈希；十折预测ID等于各折val，标签与CSV一致。'},
                 {'kind':'validation','title':'五折角色检查','detail':'PRA201有201个唯一ID，PRA310有310个唯一ID；每个样本恰好一次val、四次train，test标记为零。'}]},
 'columns':['dataset','fold','train','val','test'],'rows':receipt_rows,
 'methods':[{'language':'python','code':"counts=[dict(collections.Counter(r[f'fold_{k}'].strip().lower() for r in rows)) for k in range(5)]\nsample_roles=dict(collections.Counter(sum(r[f'fold_{k}'].strip().lower()=='val' for k in range(5)) for r in rows))"}]}]}]}
(OUT/'核查依据.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'archived_checks_passed':True,'live_remote_verified':False,'csv_rows':{'PRA201':201,'PRA310':310},'feature_files_hashed':310,'folds_prediction_labels_verified':10,'report':str(OUT/'核查说明.md')},ensure_ascii=False))
