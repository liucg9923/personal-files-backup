"""Recompute archived metrics, draw scientific plots, and build the handoff report.

Only reads server-result files. Writes local analysis/report outputs next to them.
"""
from pathlib import Path
import sys, os, json, hashlib, re, math
from datetime import datetime, timezone
from xml.sax.saxutils import escape

RUN = Path(__file__).resolve().parent.parent
PROJECT = RUN.parent.parent
sys.path.insert(0, str(PROJECT/'对实验任务的监测/报告工具依赖'))
os.environ['MPLCONFIGDIR'] = str(PROJECT/'对实验任务的监测/报告工具依赖/mpl_cache')
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.pagesizes import A4

RESULT = RUN/'结果'
PLOTS = RUN/'曲线'
PLOTS.mkdir(exist_ok=True)
ANALYSIS = RUN/'分析核验'
ANALYSIS.mkdir(exist_ok=True)
load = lambda p: json.loads(p.read_text())
audit = load(RESULT/'full_training_audit.json')
state = load(RUN/'运行状态.json')
sync = load(RUN/'同步核验.json')
assert audit['all_checks_passed'] and sync['all_sha256_match']
assert state['status']['state'] == 'complete'
assert not state['last_training_pid_alive'] and not state['tmux_session_alive']
manifest = load(RESULT/'result_files_sha256.json')
assert all(hashlib.sha256((RESULT/n).read_bytes()).hexdigest()==h for n,h in manifest.items())
assert len(manifest)==55
assert audit['original_changed_files']==[] and audit['delivered_code_changed_files']==[]

def ranks(a):
    order=np.argsort(a,kind='mergesort'); out=np.empty(len(a),float); i=0
    while i<len(a):
        j=i+1
        while j<len(a) and a[order[j]]==a[order[i]]:j+=1
        out[order[i:j]]=(i+j-1)/2+1; i=j
    return out

def metrics(y,p):
    y=np.asarray(y,dtype=float);p=np.asarray(p,dtype=float)
    return {'n':len(y),'pcc':float(np.corrcoef(y,p)[0,1]),
            'scc':float(np.corrcoef(ranks(y),ranks(p))[0,1]),
            'rmse':float(np.sqrt(np.mean((y-p)**2))),
            'mae':float(np.mean(np.abs(y-p)))}

KEYS=['pcc','scc','rmse','mae']
# Historical comparison goals from the previously agreed CoPRA benchmark record.
# These are not a fresh verification of paper protocol or a claim of current SOTA.
TARGETS={'pra201':dict(zip(KEYS,[.569,.587,1.339,1.059])),
         'pra310':dict(zip(KEYS,[.580,.589,1.391,1.129]))}
datasets={}; foldrows=[]
for ds in ('pra201','pra310'):
    root=RESULT/f'{ds}_5fold_200ep_amp'
    summary=load(root/'summary.json')
    initial=load(PROJECT/f'实验任务/02_GPU初测_预训练5轮_下游10轮/详细证据/{ds}_5fold_10ep_amp/summary.json')
    log=(RESULT/f'{ds}_5fold_200ep_amp.log').read_text()
    fold_specs=re.findall(r'FOLD (\d+): train=(\d+) val=(\d+) test=(\d+) explicit_test=(\w+)',log)
    assert len(fold_specs)==5 and all(x[4]=='False' and x[2]==x[3] for x in fold_specs)
    checks=[]; ys=[]; ps=[]; ids=[]; histories=[]
    for k in range(5):
        fold=root/f'fold_{k}'; h=load(fold/'history.json'); histories.append(h)
        assert [x['epoch'] for x in h]==list(range(1,201))
        assert all(math.isfinite(float(v)) for row in h for g in ('train','val') for v in row[g].values())
        best=max(h,key=lambda x:x['val']['pcc']); best_ep=best['epoch']
        assert best_ep==audit['fold_checks'][ds][k]['best_epoch']
        saved=load(fold/'test_metrics.json')
        # The archives are our own trusted outputs; allow_pickle is needed only for PDB string arrays.
        with np.load(fold/'test_predictions.npz',allow_pickle=True) as data:
            y=np.asarray(data['y_true'],float); p=np.asarray(data['y_pred'],float)
            names=[str(x) for x in data['pdb']]
        m=metrics(y,p)
        assert np.isfinite(y).all() and np.isfinite(p).all()
        assert all(abs(m[key]-saved[key])<1e-9 for key in KEYS)
        assert all(abs(saved[key]-best['val'][key])<1e-6 for key in KEYS)
        assert all(audit['fold_checks'][ds][k]['codebooks_bitwise_equal'].values())
        check={'dataset':ds.upper(),'fold':k,'train_n':int(fold_specs[k][1]),'eval_n':len(y),
               'best_epoch':best_ep,**m,'last_train_pcc':h[-1]['train']['pcc'],
               'last_val_pcc':h[-1]['val']['pcc'],'last_val_rmse':h[-1]['val']['rmse'],
               'prediction_metrics_match':True,'reported_metrics_match_selected_validation':True}
        checks.append(check);foldrows.append(check);ys.extend(y);ps.extend(p);ids.extend(names)
    assert len(ids)==len(set(ids))==int(ds[3:])
    oof=metrics(ys,ps)
    assert all(abs(oof[key]-summary['oof_concatenated'][key])<1e-9 for key in KEYS)
    for key in KEYS:
        values=[f[key] for f in checks]
        assert abs(float(np.mean(values))-summary[key]['mean'])<1e-9
        assert abs(float(np.std(values,ddof=0))-summary[key]['std'])<1e-9
    datasets[ds]={'summary':summary,'initial':initial,'folds':checks,'oof':oof,'histories':histories}

pre=[json.loads(line) for line in (RESULT/'pretrain_all310_100ep/history.jsonl').read_text().splitlines() if line.strip()]
assert len(pre)==300
prestats={}
for stage in ('protein','rna','complex'):
    rows=[x for x in pre if x['stage']==stage]
    assert [x['epoch'] for x in rows]==list(range(1,101))
    assert all(x['structures_seen']==310 for x in rows)
    assert all(math.isfinite(v) for x in rows for v in x.values() if isinstance(v,(float,int)))
    prestats[stage]={'first':rows[0],'last':rows[-1],
                     'mean_reconstruction_61_80':float(np.mean([x['reconstruction_loss'] for x in rows[60:80]])),
                     'mean_reconstruction_81_100':float(np.mean([x['reconstruction_loss'] for x in rows[80:100]])),
                     'total_dead_resets':sum(x['dead_codes_reset'] for x in rows)}
errors=[]
for p in RESULT.glob('*.log'):
    for i,line in enumerate(p.read_text(errors='replace').splitlines()):
        if re.search(r'Traceback|RuntimeError|AssertionError|CUDA.*out of memory|\bNaN\b',line,re.I):
            errors.append({'file':p.name,'line':i+1,'text':line})
assert not errors,errors
proof={'verified_utc':datetime.now(timezone.utc).isoformat(),'server_evidence_cutoff':state['remote_checked'],
       'all_checks_passed':True,'pretrain_epoch_count':300,'downstream_epoch_count':2000,
       'prediction_metrics_recomputed':True,'fold_means_and_population_stds_recomputed':True,
       'oof_ids_unique':{'pra201':201,'pra310':310},'all_result_sha256_match':True,
       'hashed_result_files':len(manifest),'checkpoint_files':len(list(RESULT.rglob('*.pt'))),
       'folds':foldrows,'pretrain':prestats,'error_matches':errors,
       'reference_targets':{'values':TARGETS,'source':'Previously agreed CoPRA reference in task record; not a newly verified paper protocol.'}}
(ANALYSIS/'独立复算与最终核查.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n')

# Publication-quality static plots: raw histories, no smoothing or invented points.
plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,
                     'figure.facecolor':'white','savefig.facecolor':'white'})
for ds,d in datasets.items():
    fig,axes=plt.subplots(5,2,figsize=(9.2,10.5),sharex=True)
    for k,h in enumerate(d['histories']):
        epochs=[x['epoch'] for x in h];best=d['folds'][k]['best_epoch']
        for j,metric in enumerate(('pcc','rmse')):
            ax=axes[k,j]
            for g,c in [('train','#437a9e'),('val','#c05a36')]:
                ax.plot(epochs,[x[g][metric] for x in h],color=c,lw=1.1,label=g)
            ax.axvline(best,color='#777777',ls='--',lw=.8)
            ax.scatter([best],[h[best-1]['val'][metric]],s=22,color='#c05a36',zorder=3)
            ax.set_title(f'Fold {k} | {metric.upper()} | selected epoch {best}',fontsize=9)
            ax.set_xlim(1,200);ax.grid(alpha=.18)
            if metric=='pcc':ax.set_ylim(-.2,1.0)
            if k==4:ax.set_xlabel('Epoch')
    axes[0,0].legend(loc='lower right',frameon=False)
    fig.suptitle(f'{ds.upper()} | train / validation | best validation PCC selection',fontsize=12)
    fig.tight_layout(rect=(0,0,1,.975))
    fig.savefig(PLOTS/f'{ds}_learning_curves.png',dpi=180)
    fig.savefig(PLOTS/f'{ds}_learning_curves.svg')
    plt.close(fig)
fig,axes=plt.subplots(3,3,figsize=(10,7.7))
for j,stage in enumerate(('protein','rna','complex')):
    rows=[x for x in pre if x['stage']==stage]
    for i,(metric,label) in enumerate([('reconstruction_loss','Reconstruction loss'),('active_codes','Active codes / 256'),('perplexity','Code usage perplexity')]):
        ax=axes[i,j];ax.plot([x['epoch'] for x in rows],[x[metric] for x in rows],color=['#347d92','#40865c','#b87936'][j],lw=1.3)
        if i==0:ax.set_title(stage.title())
        if j==0:ax.set_ylabel(label)
        if i==2:ax.set_xlabel('Epoch')
        if i==1:ax.set_ylim(0,270)
        ax.grid(alpha=.2);ax.set_xlim(1,100)
fig.suptitle('All 310 structures | fixed random encoders | 100 epochs per stage',fontsize=12)
fig.tight_layout(rect=(0,0,1,.965))
fig.savefig(PLOTS/'pretrain_curves.png',dpi=180);fig.savefig(PLOTS/'pretrain_curves.svg');plt.close(fig)

def mdtable(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|']+['| '+' | '.join(map(str,row))+' |' for row in rows])
mainrows=[[ds.upper()]+[f"{d['summary'][k]['mean']:.4f} ± {d['summary'][k]['std']:.4f}" for k in KEYS] for ds,d in datasets.items()]
comprows=[]
for ds,d in datasets.items():
    comprows += [[ds.upper(),'初测 5 / 10']+[f"{d['initial'][k]['mean']:.4f}" for k in KEYS],
                 [ds.upper(),'本轮 100 / 200']+[f"{d['summary'][k]['mean']:.4f}" for k in KEYS],
                 [ds.upper(),'既定 CoPRA 参考']+[f'{TARGETS[ds][k]:.4f}' for k in KEYS]]
detailrows=[[r['dataset'],r['fold'],r['train_n'],r['eval_n'],r['best_epoch']]+[f'{r[k]:.4f}' for k in KEYS] for r in foldrows]
prerows=[[st.title(),f"{v['first']['reconstruction_loss']:.6f}",f"{v['last']['reconstruction_loss']:.6f}",f"{v['last']['active_codes']}/256",f"{v['last']['perplexity']:.2f}",v['total_dead_resets']] for st,v in prestats.items()]
oofrows=[[ds.upper(),d['oof']['n']]+[f"{d['oof'][k]:.4f}" for k in KEYS] for ds,d in datasets.items()]
configrows=[['随机种子','42；从同一随机初始化重新训练，不是优化器续训'],['计算环境','jlu4090d / RTX 4090 D 物理5号 / 已有 dassl 环境'],['预训练','全部310个结构；Protein、RNA、Complex 各100轮；batch=2'],['下游','PRA201、PRA310 各5折，每折200轮；batch=8；AMP开启'],['优化设置','Adam lr=1e-4；weight_decay=3e-6；早停 patience=201'],['学习率调度','保留 ReduceLROnPlateau；patience=15，factor=0.5，min_lr=1e-6'],['模型','双分支几何编码器＋三套VQ码本＋Joint几何注意力＋回归头'],['关键尺寸','节点128维；每套码本256项；分支/Joint各2层；dropout=0.1']]
started=state['status']['started'];ended=state['status']['finished']
runtime=(datetime.fromisoformat(ended)-datetime.fromisoformat(started)).total_seconds()/3600
boundaries=[
    '两套原有划分均没有独立 test。每折按最佳 val PCC 选择 checkpoint，随后在同一 val 上报告四项指标；不是四项指标分别挑最优，也不是第200轮模型的统一成绩。',
    '全部 PRA310 结构参加无标签预训练，没有读取亲和力标签，但会看到与下游评估折重叠的结构。这个设置不能称作完全未见测试输入的独立评估。',
    '固定的是随机初始化编码器。预训练只更新码本与辅助重建头；下游冻结码本、训练编码器与回归头。未提供外部训练好的编码器。',
    '本轮没有 Optuna 搜索、独立测试、同预算随机码本对照或多随机种子重复。不能把相对初测的改善单独归因于码本预训练，也不能认定该架构优于其他架构。',
    '“每轮 val 后 test、按四种 val 指标分别选模型、全局最优 test”等后续讨论没有混入本轮。现有记录保留每轮 train/val 指标，但只保存每折最佳 val PCC 的模型；不能追溯任意轮次在新的独立测试集上的预测。',
    '本轮未执行双模型伪标签筛选、数据生成或使用 test 标签训练教师模型。'
]
findings=[
    '完整训练和核验通过，但两套数据的四项五折均值均未达到此前约定的 CoPRA 参考数值。本轮没有“已超越”的结论。',
    '相较预训练5轮、下游10轮的初测，两套数据的 PCC/SCC 均提高，RMSE/MAE 均降低；本轮同时增加了两个阶段的训练量，无法据此分离各阶段的贡献。',
    'PRA201 最佳 val PCC 轮次为 9、37、33、18、16；PRA310 为 53、31、27、8、29。十折的最佳轮次都早于第54轮，后续训练没有刷新这些验证 PCC 纪录。',
    '后期训练 PCC 较高，但验证表现没有同步改善，曲线呈现训练与验证分离。这与过拟合相符，仍不足以断言唯一原因或证明某个模块无效。',
    'Complex 码本第100轮只使用106/256项，perplexity约17.90，累计重置4820次，使用集中值得继续检查。重置次数是累计事件，不是不同码的数量；仅凭这些统计不能认定码本已塌缩。'
]
md=['# 正式训练完成：码本100轮、下游200轮','',
    f'实验标识：`20260919_seed42_pre100_down200`。服务器运行于北京时间 {started[11:19]} 至 {ended[11:19]}（2026-09-19），约 {runtime:.2f} 小时。',
    '', '**结论：规定训练量与冻结/文件核验均通过；结果较短程初测改善，但尚未达到两套数据的既定参考目标。以下成绩属于按最佳验证 PCC 选模型后的验证结果，不是独立测试性能。**','',
    '## 五折均值与比较口径','',mdtable(['数据集','PCC ↑','SCC ↑','RMSE ↓','MAE ↓'],mainrows),'',
    '各折等权；±为总体标准差（ddof=0），不是置信区间。四项指标来自每折同一个最佳 val PCC checkpoint。RMSE/MAE沿用亲和力标签尺度（kcal/mol）。','',
    mdtable(['数据集','训练设置','PCC ↑','SCC ↑','RMSE ↓','MAE ↓'],comprows),'',
    '5/10与100/200分别表示每个预训练阶段轮数/每折下游轮数。CoPRA数值沿用此前任务中核定的比较目标，本次没有重新核验论文全部协议；由于评估设置边界，以上只作数值参照，不是严格公平性或显著性结论。','',
    '## 实验配置','',mdtable(['项目','设置'],configrows),'',
    '原始项目、共享数据和原划分只读复用；本轮在独立的 rnaprotein_vq_pretrain_20260919 副本中完成。','',
    '## 曲线观察','']+['- '+x for x in findings]+['',
    '![三阶段预训练曲线](曲线/pretrain_curves.png)','',
    '![PRA201训练曲线](曲线/pra201_learning_curves.png)','',
    '![PRA310训练曲线](曲线/pra310_learning_curves.png)','',
    '曲线为完整原始 epoch 记录，没有平滑。下游蓝线为 train、橙线为 val，竖虚线/点标记该折最佳 val PCC 轮次。训练指标在训练模式下逐批收集，与评估模式的验证指标不完全同口径，不能把两条线的差值当成精确泛化误差估计。','',
    '## 三阶段码本结果','',mdtable(['阶段','首轮重建损失','第100轮重建损失','活跃码数','perplexity','累计重置'],prerows),'',
    '三种任务损失的定义不同，不横向比较绝对大小。每轮随机遮蔽、死码重置也会引入波动。Protein末段损失变化较小，不能仅因完成100轮宣称三套码本均已收敛。','',
    '## 十折明细','',mdtable(['数据集','折','train数','评估数','最佳轮次','PCC','SCC','RMSE','MAE'],detailrows),'',
    '## 拼接折外预测（OOF）','',mdtable(['数据集','样本数','PCC','SCC','RMSE','MAE'],oofrows),'',
    '每个样本在其所属验证折中出现一次；OOF在拼接预测上重新计算，不能与上面的五折均值混用。由于每折模型依赖该折验证分数选择，OOF也不是未参与选择的独立测试。','',
    '## 完成与完整性证据','',
    '- 三阶段合计300个预训练epoch，每个epoch覆盖310个结构；下游10折各200个epoch，合计2000个epoch。',
    '- 服务器按种子42复现初始化，验证预训练编码器保持不变、三码本更新；下游10个checkpoint的三码本均逐位等于预训练码本，编码器确有更新。',
    '- 所有checkpoint参数、逐轮训练/验证指标均为有限值；三个训练步骤退出码均为0。',
    '- 原项目/共享输入清单中的345个既有文件及42个交付文件均无变化。核验范围以保存的清单为准，不代表检查整台服务器。',
    '- 本地55个结果文件（含14个权重文件）SHA-256全部匹配；由保存的逐样本预测独立复算十折指标、两套五折均值/总体标准差和OOF指标，全部吻合。',
    '- 核查时本任务训练PID和tmux已退出，5号GPU为18 MiB、利用率0%；未停止其他用户进程。','',
    '## 必须保留的解释边界','']+['- '+x for x in boundaries]+['',
    '## 交付与复核','',
    '- `正式训练结果报告.pdf`：可直接转交师兄阅读。',
    '- `正式训练结果报告.md`：同目录的可编辑完整说明。',
    '- `正式训练报告与证据.zip`：报告、曲线、原始日志、统计、预测、核验记录；不含权重和原始特征数据。',
    '- `正式训练模型权重.zip`：14个权重文件及其哈希清单。',
    '- `结果/pretrain_all310_100ep/pretrained_codebooks.pt`：下游可加载的预训练权重。',
    '- `结果/pra201_5fold_200ep_amp/fold_0` 至 `fold_4`、PRA310同名目录：每折最佳val PCC模型、预测和200轮历史。',
    '- `结果/full_training_audit.json`、`同步核验.json`、`分析核验/独立复算与最终核查.json`：训练、冻结、文件与数值核验证据。',
    '', '原始训练代码交付包保留在上级的 `01_代码交付与本地验证/`。权重包不包含原始结构数据或conda环境。下一阶段应先落实独立test及统计规则，再决定新的对照或调参实验；本次归档不会自动启动新训练。','']
(RUN/'正式训练结果报告.md').write_text('\n'.join(md))

# A concise six-page Chinese handoff PDF, using the same verified data.
pdfmetrics.registerFont(TTFont('ReportCN', '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'))
W,H=A4; margin=38; usable=W-2*margin
styles={
 'title':ParagraphStyle('title',fontName='ReportCN',fontSize=22,leading=29,textColor=colors.HexColor('#173C52'),spaceAfter=14),
 'h':ParagraphStyle('h',fontName='ReportCN',fontSize=15,leading=21,textColor=colors.HexColor('#173C52'),spaceBefore=9,spaceAfter=9),
 'body':ParagraphStyle('body',fontName='ReportCN',fontSize=10,leading=16,spaceAfter=8,wordWrap='CJK'),
 'small':ParagraphStyle('small',fontName='ReportCN',fontSize=8.3,leading=12,spaceAfter=6,wordWrap='CJK'),
}
story=[]
def para(t,style='body'):
    story.append(Paragraph(escape(t),styles[style]))
def table(headers,rows,widths=None,size=8.4):
    cellstyle=ParagraphStyle('cell',fontName='ReportCN',fontSize=size,leading=size+4,wordWrap='CJK')
    data=[[Paragraph(escape(str(x)),cellstyle) for x in row] for row in [headers]+rows]
    t=Table(data,colWidths=widths or [usable/len(headers)]*len(headers),repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e9f1f5')),('VALIGN',(0,0),(-1,-1),'TOP'),
                          ('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#8ca9b6')),('LINEBELOW',(0,1),(-1,-1),.25,colors.HexColor('#dbe3e7')),
                          ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    story.append(t);story.append(Spacer(1,10))
def plot(name,height):
    from PIL import Image as PILImage
    p=PLOTS/name
    with PILImage.open(p) as im:iw,ih=im.size
    width=min(usable,height*iw/ih)
    story.append(Image(str(p),width=width,height=width*ih/iw))
def newpage():story.append(PageBreak())
para('正式训练完成\n码本100轮 · 下游200轮','title')
para('2026-09-19 | 随机种子42 | PRA201 + PRA310 五折','small')
para('训练量与核验全部通过；结果较初测改善，但两套数据均未达到既定参考目标。以下是按最佳验证PCC选模型后的验证结果，不是独立测试。')
table(['数据集','PCC ↑','SCC ↑','RMSE ↓','MAE ↓'],mainrows,[65]+[(usable-65)/4]*4)
para('各折等权均值 ± 总体标准差（ddof=0）。每折四项指标均来自同一个checkpoint。','small')
para('与初测和既定参考目标的数值比较','h')
table(['数据集','设置','PCC','SCC','RMSE','MAE'],comprows,[57,106]+[(usable-163)/4]*4,8.2)
para('5/10：预训练每阶段5轮、下游每折10轮；100/200：本次正式训练。参考值沿用此前约定的CoPRA目标，未在本轮重新验证论文评估协议，不能据此宣称严格公平比较。','small')
para(f'北京时间14:41:38启动，18:14:54完成训练及服务器审计，约{runtime:.2f}小时。三个码本共300轮；下游十折共2000轮。')
para('本地55个结果文件哈希全部匹配，包含14个权重文件；原清单345个文件及42个交付文件无变化。')
newpage()
para('三阶段码本：完成训练不等于证明收敛','title')
table(['阶段','首轮损失','100轮损失','活跃码','perplexity','累计重置'],prerows,[63,83,83,78,91,usable-398],8.2)
plot('pretrain_curves.png',400)
para('图中每个点来自一个完整epoch；三列分别为Protein、RNA、Complex，三行分别为重建损失、活跃码数量、使用分布perplexity。没有平滑。','small')
para('Complex第100轮使用106/256项，perplexity约17.90，分配较集中；4820是累计重置事件数。需要结合后续对照判断，不能单凭这两个数认定码本塌缩。')
para('各任务损失定义不同，且随机遮蔽与重置会引入波动；没有独立的预训练验证集，因此不宣称已经收敛。')
newpage()
para('PRA201：最佳验证轮次出现在9至37轮','title')
plot('pra201_learning_curves.png',580)
para('蓝色=train，橙色=val；虚线和点标记每折最佳val PCC轮次，RMSE图使用同一轮次标记。所有折仍完整训练到200轮。','small')
para('训练拟合继续改善，验证PCC未同步提高。该现象与过拟合相符，但还不能确定唯一原因。训练与验证指标分别在训练/评估模式收集，也会影响两条曲线的直接比较。')
newpage()
para('PRA310：最佳验证轮次出现在8至53轮','title')
plot('pra310_learning_curves.png',580)
para('五折最佳val PCC轮次依次为53、31、27、8、29。报告成绩来自这些轮次的checkpoint，不是第200轮模型。','small')
para('五折PCC均值为0.4996，既定参考为0.5800；四项指标均未达到参考目标。增加轮数没有让后期模型自动超过早期最佳验证结果。')
newpage()
para('十折明细与拼接预测','title')
table(['数据集','折','train','评估','最佳轮','PCC','SCC','RMSE','MAE'],detailrows,[61,26,39,39,45,70,70,70,usable-420],7.8)
para('拼接各折预测后重新计算（OOF）','h')
table(['数据集','样本数','PCC','SCC','RMSE','MAE'],oofrows,[65,60]+[(usable-125)/4]*4)
para('每个样本在其所属验证折出现一次；PRA201为201个唯一ID，PRA310为310个。OOF相关系数不等于五折相关系数均值，不能混用比较口径。')
para('上述十折指标、均值/总体标准差与OOF指标已根据保存的逐样本预测独立复算，并与服务器结果逐项核对。')
para('评估样本同时参与了该折最佳轮次选择，因此这些OOF分数也不构成完全独立的测试。')
newpage()
para('复核证据、适用边界与交付','title')
para('实际训练设置','h')
table(['项目','设置'],configrows[:6],[95,usable-95],8.6)
para('冻结与原文件核验','h')
para('预训练编码器保持固定随机初始化，三个码本更新；下游十个checkpoint的码本逐位不变，编码器有更新。全部参数及逐轮指标有限，三个阶段进程退出码均为0。')
para('原项目/共享输入345个清单文件、42个交付文件哈希无变化；本地55个结果文件匹配服务器。结束核查时任务进程及tmux已退出，5号GPU为18 MiB、0%。')
para('解释边界','h')
for text in (boundaries[0],boundaries[1],boundaries[3],boundaries[4]):para(text,'small')
para('交付文件','h')
para('同目录提供完整Markdown报告、曲线、原始日志与预测、核验记录，以及两个压缩包：报告与证据包（不含权重）；模型权重包（14个权重及哈希清单）。','small')
para('本轮没有执行新讨论的伪标签生成或Optuna。独立test与后续统计规则仍需落实，本次归档不自动启动下一轮实验。','small')

def footer(c,doc):
    c.setStrokeColor(colors.HexColor('#c6d6de'));c.line(margin,32,W-margin,32)
    c.setFont('ReportCN',8);c.setFillColor(colors.HexColor('#61727c'))
    c.drawString(margin,20,'20260919_seed42_pre100_down200 | 核验后的验证结果')
    c.drawRightString(W-margin,20,str(doc.page))
pdf=RUN/'正式训练结果报告.pdf'
SimpleDocTemplate(str(pdf),pagesize=A4,rightMargin=margin,leftMargin=margin,topMargin=35,bottomMargin=44,
                  title='正式训练结果报告：码本100轮、下游200轮',author='实验结果归档').build(story,onFirstPage=footer,onLaterPages=footer)
print(json.dumps({'all_checks_passed':True,'pdf':str(pdf),'fold_results':foldrows,
                  'pretrain_last20':{k:(v['mean_reconstruction_61_80'],v['mean_reconstruction_81_100']) for k,v in prestats.items()}},ensure_ascii=False,indent=2))
