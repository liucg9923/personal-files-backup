#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import argparse,json,random,sys
from argparse import Namespace
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from scipy.stats import pearsonr,spearmanr
from torch.utils.data import DataLoader
from config import PRA201_CSV,PRA310_CSV,PROCESSED_DIR,RUNS_DIR
from dataset import PRADataset,collate,move
from model import PRAHierarchicalJointRegressor
from pretrain_io import read_checkpoint, load_for_finetuning
from selection_metrics import ValidationSelections, summarize_selections, METRICS


def seed_all(s):random.seed(s);np.random.seed(s);torch.manual_seed(s);torch.cuda.manual_seed_all(s)
def metrics(y,p):
    y=np.asarray(y,float);p=np.asarray(p,float);e=y-p;m={"n":int(len(y)),"mse":float(np.mean(e*e)),"rmse":float(np.sqrt(np.mean(e*e))),"mae":float(np.mean(np.abs(e)))}
    if len(y)>1 and y.std()>1e-12 and p.std()>1e-12:m["pcc"]=float(pearsonr(y,p).statistic);m["scc"]=float(spearmanr(y,p).statistic)
    else:m["pcc"]=m["scc"]=float("nan")
    return m

def split(df,k):
    c=f"fold_{k}";t=df[c].astype(str).str.strip().str.lower();tr=df[t=="train"].copy();va=df[t=="val"].copy();te=df[t=="test"].copy()
    if len(tr)==0 or len(va)==0:raise ValueError(f"{c}: train={len(tr)} val={len(va)} test={len(te)}")
    explicit=len(te)>0
    if not explicit:te=va.copy()
    return tr,va,te,explicit

def loader(df,root,bs,nw,shuffle):return DataLoader(PRADataset(df,root),batch_size=bs,shuffle=shuffle,num_workers=nw,pin_memory=torch.cuda.is_available(),persistent_workers=nw>0,collate_fn=collate)
def slice_graph_batch(batch, start, end):
    """Slice on CPU first so the effective batch never resides on the GPU."""
    return {key: value[start:end] for key, value in batch.items()}


def resolve_amp_dtype(name, device):
    if name == "auto":
        return torch.bfloat16 if device.type == "cuda" and torch.cuda.is_bf16_supported() else torch.float16
    return {"bfloat16": torch.bfloat16, "float16": torch.float16}[name]


def run(model,ld,dev,opt=None,scaler=None,amp=True,max_batches=None,micro_batch_size=None,amp_dtype=torch.float16):
    tr=opt is not None;model.train(tr);ys=[];ps=[]
    for batch_index,(pb,rb,y,_) in enumerate(ld):
        if tr:opt.zero_grad(set_to_none=True)
        size=len(y);chunk=micro_batch_size or size
        if chunk < 1:raise ValueError("micro_batch_size must be positive")
        for start in range(0,size,chunk):
            end=min(start+chunk,size)
            mp=move(slice_graph_batch(pb,start,end),dev);mr=move(slice_graph_batch(rb,start,end),dev);target=y[start:end].to(dev)
            with torch.set_grad_enabled(tr), torch.amp.autocast("cuda", enabled=(amp and dev.type=="cuda"),dtype=amp_dtype):
                pred=model(mp,mr)
                # Weight by sample count, including the final partial effective batch.
                loss=F.mse_loss(pred,target,reduction="sum")/size
            if not torch.isfinite(loss):raise FloatingPointError("Nonfinite affinity loss")
            if tr:
                if scaler and scaler.is_enabled():scaler.scale(loss).backward()
                else:loss.backward()
            ys.append(target.detach().float().cpu().numpy());ps.append(pred.detach().float().cpu().numpy())
            del mp,mr,target,pred,loss
        if tr:
            if scaler and scaler.is_enabled():
                scaler.unscale_(opt);torch.nn.utils.clip_grad_norm_(model.trainable_parameters(),1.0);scaler.step(opt);scaler.update()
            else:torch.nn.utils.clip_grad_norm_(model.trainable_parameters(),1.0);opt.step()
        if max_batches and batch_index+1>=max_batches:break
    y=np.concatenate(ys);p=np.concatenate(ps);m=metrics(y,p);m["loss"]=m["mse"];return m,y,p
def snap(m):return {k:v.detach().cpu().clone() for k,v in m.state_dict().items()}


def make_scheduler(optimizer, metric):
    # Relative thresholds can treat unchanged negative correlations as progress.
    correlation = metric in ("scc", "pcc")
    return torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max" if correlation else "min", factor=.5, patience=15,
        min_lr=1e-6, threshold_mode="abs" if correlation else "rel", threshold=1e-4)


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--dataset",choices=["PRA201","PRA310"],default="PRA201");ap.add_argument("--csv",default=None);ap.add_argument("--processed-dir",default=str(PROCESSED_DIR));ap.add_argument("--out-dir",default=None)
    ap.add_argument("--gpu",type=int,default=0);ap.add_argument("--epochs",type=int,default=300);ap.add_argument("--patience",type=int,default=50);ap.add_argument("--batch-size",type=int,default=8);ap.add_argument("--eval-batch-size",type=int,default=8);ap.add_argument("--num-workers",type=int,default=2)
    ap.add_argument("--lr",type=float,default=1e-4);ap.add_argument("--weight-decay",type=float,default=3e-6);ap.add_argument("--seed",type=int,default=42);ap.add_argument("--amp",action=argparse.BooleanOptionalAction,default=True)
    ap.add_argument("--micro-batch-size",type=int,default=None,help="GPU samples per forward; --batch-size remains the effective optimizer batch")
    ap.add_argument("--activation-checkpointing",action=argparse.BooleanOptionalAction,default=False)
    ap.add_argument("--amp-dtype",choices=["auto","bfloat16","float16"],default="auto")
    ap.add_argument("--node-feat-dim",type=int,default=128);ap.add_argument("--pair-feat-dim",type=int,default=64);ap.add_argument("--joint-pair-feat-dim",type=int,default=32)
    ap.add_argument("--pretrained",help="Single-stage joint pretrained_codebooks.pt; loads the structural backbone and freezes all codebooks")
    ap.add_argument("--pretrained-mode",choices=["backbone","codebooks-only"],default="backbone",help="Load backbone (default), or only frozen codebooks with all other modules randomly initialized")
    ap.add_argument("--pretrained-depth-policy",choices=["strict","repeat-last"],default="strict",help="Explicit depth transfer: preserve matching layers, copy last pretrained block for added layers")
    ap.add_argument("--scheduler-metric",choices=["mse","rmse","scc","pcc"],default="pcc")
    ap.add_argument("--validation-only",action="store_true",help="HPO: do not evaluate test partitions")
    ap.add_argument("--codebook-size",type=int,default=256)
    ap.add_argument("--vq-normalize",action=argparse.BooleanOptionalAction,default=False)
    ap.add_argument("--folds",type=int,nargs="+",default=list(range(5)))
    ap.add_argument("--max-train-batches",type=int,help="Smoke test only")
    ap.add_argument("--threads",type=int,default=4)
    ap.add_argument("--correlation-mode",choices=["min","max"],default="max",help="Direction for the separate SCC/PCC checkpoint reports; legacy early stopping still maximizes PCC")
    # 2+2+2 GABlocks = 6 blocks total, same count as the former 3-layer+3-layer dual model, but now with a joint stage.
    ap.add_argument("--branch-layers",type=int,default=2);ap.add_argument("--joint-layers",type=int,default=2)
    ap.add_argument("--cutoff",type=float,default=15.0);ap.add_argument("--knn",type=int,default=15);ap.add_argument("--mask-ratio",type=float,default=0.15);ap.add_argument("--mlp-hidden",type=int,default=128);ap.add_argument("--dropout",type=float,default=0.1);a=ap.parse_args()
    if len(set(a.folds))!=len(a.folds) or any(k not in range(5) for k in a.folds):ap.error("folds must be unique values in 0..4")
    if a.epochs<1 or a.threads<1 or (a.max_train_batches is not None and a.max_train_batches<1):ap.error("epochs/threads/max-train-batches must be positive")
    if a.patience < 0:ap.error("patience must be >= 0; 0 disables early stopping")
    if a.micro_batch_size is not None and a.micro_batch_size < 1:ap.error("micro-batch-size must be positive")
    torch.set_num_threads(a.threads)
    if a.pretrained_mode == "codebooks-only" and not a.pretrained:
        ap.error("--pretrained-mode codebooks-only requires --pretrained")
    pretrain_meta=None
    if a.pretrained_depth_policy != "strict" and (not a.pretrained or a.pretrained_mode != "backbone"):
        ap.error("Depth transfer requires --pretrained and --pretrained-mode backbone")
    if a.pretrained:
        ck=read_checkpoint(a.pretrained)
        for key,value in ck["model_args"].items():
            flag="--"+key.replace("_","-")
            explicit=any(x==flag or x.startswith(flag+"=") or x=="--no-"+key.replace("_","-") for x in sys.argv[1:])
            if explicit and key in ("branch_layers","joint_layers") and a.pretrained_depth_policy == "repeat-last":
                continue
            if explicit and getattr(a,key)!=value:ap.error(f"{flag} conflicts with pretrained checkpoint ({value})")
            setattr(a,key,value)
        pretrain_meta=ck["protocol"]
        if a.pretrained_mode == "codebooks-only":
            print("Loading ONLY three frozen codebooks; encoders, Joint modules and affinity head are randomly initialized.")
        else:
            print("Loading pretrained encoders + learned codebooks; fine-tuning encoders, freezing codebooks.")
    else:
        print("BASELINE: no pretrained checkpoint; codebooks remain random under the original MSE-only training.")
    csv=Path(a.csv) if a.csv else (PRA201_CSV if a.dataset=="PRA201" else PRA310_CSV);out=Path(a.out_dir) if a.out_dir else RUNS_DIR/f"{a.dataset.lower()}_rich_branch_joint_interface256";out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):raise FileExistsError(f"Output directory is not empty: {out}")
    df=pd.read_csv(csv);dev=torch.device(f"cuda:{a.gpu}" if torch.cuda.is_available() else "cpu")
    amp_dtype=resolve_amp_dtype(a.amp_dtype,dev)
    a.resolved_amp_dtype=str(amp_dtype) if a.amp and dev.type=="cuda" else "float32"
    print(f"Effective batch={a.batch_size}, micro batch={a.micro_batch_size or a.batch_size}, AMP={a.resolved_amp_dtype}, activation checkpointing={a.activation_checkpointing}",flush=True)
    args=Namespace(node_feat_dim=a.node_feat_dim,pair_feat_dim=a.pair_feat_dim,joint_pair_feat_dim=a.joint_pair_feat_dim,branch_layers=a.branch_layers,joint_layers=a.joint_layers,cutoff=a.cutoff,knn=a.knn,mask_ratio=a.mask_ratio,codebook_size=a.codebook_size,vq_normalize=a.vq_normalize)
    args.activation_checkpointing=a.activation_checkpointing
    protocol={"pretraining":pretrain_meta,"model_args":vars(args),"train_args":vars(a),
              "selection":"per-metric validation checkpoints" if a.validation_only else "legacy best_model.pt: maximum validation PCC", "folds":a.folds,
              "scheduler_threshold_mode":"abs" if a.scheduler_metric in ("scc","pcc") else "rel",
              "additional_selections":{"mse":"min","rmse":"min","scc":a.correlation_mode,"pcc":a.correlation_mode},
              "early_stopping":"maximum validation PCC; patience=0 disables early stopping",
              "smoke_test":a.max_train_batches is not None or (pretrain_meta or {}).get("smoke_test",False),
              "note":"When no test rows exist, reported evaluation reuses selection validation; not an independent test."}
    (out/"run_protocol.json").write_text(json.dumps(protocol,indent=2))
    rows=[];oy=[];op=[];oids=[];of=[];selection_rows=[]
    for k in a.folds:
        seed_all(a.seed);tr,va,te,explicit=split(df,k);print(f"\nFOLD {k}: train={len(tr)} val={len(va)} test={len(te)} explicit_test={explicit}")
        ltr=loader(tr,a.processed_dir,a.batch_size,a.num_workers,True);lva=loader(va,a.processed_dir,a.eval_batch_size,a.num_workers,False);lte=None if a.validation_only else loader(te,a.processed_dir,a.eval_batch_size,a.num_workers,False)
        model=PRAHierarchicalJointRegressor(args,a.mlp_hidden,a.dropout).to(dev)
        if a.pretrained:
            load_for_finetuning(model,a.pretrained,mode=a.pretrained_mode,depth_policy=a.pretrained_depth_policy)
            if hasattr(model,"pretrained_load_report"):
                (out/f"pretrained_load_fold_{k}.json").write_text(json.dumps(model.pretrained_load_report,indent=2),encoding="utf-8")
        frozen_codes={n:p.detach().clone() for n,p in model.named_parameters() if "_vq.codebook" in n} if a.pretrained else {}
        if not explicit:print("EVALUATION: validation reused for reporting; no independent test partition.")
        pc=model.parameter_counts()
        print(f"MODEL PARAMETERS: total={pc['total']:,} trainable={pc['trainable']:,}")
        if k==0:
            print("  breakdown: " + " | ".join(
                f"{name}={value:,}" for name,value in pc.items()
                if name not in ("total","trainable")
            ))
            print(f"  joint latent: Protein=[hP,0], RNA=[0,hR], {a.node_feat_dim*2}D -> {a.node_feat_dim}D -> Joint GA")
        scheduler_mode="min" if a.scheduler_metric in ("mse","rmse") else "max"
        opt=torch.optim.Adam(model.trainable_parameters(),lr=a.lr,weight_decay=a.weight_decay);sch=make_scheduler(opt,a.scheduler_metric);scaler=torch.amp.GradScaler("cuda",enabled=(a.amp and dev.type=="cuda" and amp_dtype==torch.float16))
        best=float("-inf");best_ep=-1;state=None;bad=0;hist=[]
        fd=out/f"fold_{k}"
        selections=ValidationSelections(fd,a.correlation_mode)
        for ep in range(1,a.epochs+1):
            if dev.type=="cuda":torch.cuda.reset_peak_memory_stats(dev)
            mt,_,_=run(model,ltr,dev,opt,scaler,a.amp,a.max_train_batches,a.micro_batch_size,amp_dtype);mv,_,_=run(model,lva,dev,None,None,a.amp,micro_batch_size=a.micro_batch_size,amp_dtype=amp_dtype);val_pcc=mv["pcc"]
            scheduler_value=mv[a.scheduler_metric]
            sch.step(scheduler_value if np.isfinite(scheduler_value) else (float("inf") if scheduler_mode=="min" else float("-inf")))
            imp=np.isfinite(val_pcc) and val_pcc>best+1e-12
            if imp:best=val_pcc;best_ep=ep;state=None if a.validation_only else snap(model);bad=0
            else:bad+=1
            improved=selections.update(ep,mt,mv,model,vars(args),vars(a))
            hist.append({"epoch":ep,"train":mt,"val":mv,"lr":opt.param_groups[0]["lr"]})
            if dev.type=="cuda":
                hist[-1].update(cuda_peak_allocated_gib=torch.cuda.max_memory_allocated(dev)/2**30,cuda_peak_reserved_gib=torch.cuda.max_memory_reserved(dev)/2**30)
            with (fd/"history.jsonl").open("a",encoding="utf-8") as history_file:
                history_file.write(json.dumps(hist[-1])+"\n")
            print(f"ep {ep:03d} train loss={mt['loss']:.4f} RMSE={mt['rmse']:.4f} MAE={mt['mae']:.4f} PCC={mt['pcc']:.4f} SCC={mt['scc']:.4f}", flush=True)
            print(f"ep {ep:03d} val   loss={mv['loss']:.4f} RMSE={mv['rmse']:.4f} MAE={mv['mae']:.4f} PCC={mv['pcc']:.4f} SCC={mv['scc']:.4f}" + (" *BEST*" if imp else ""), flush=True)
            if dev.type=="cuda":print(f"CUDA peak: allocated={hist[-1]['cuda_peak_allocated_gib']:.2f} GiB reserved={hist[-1]['cuda_peak_reserved_gib']:.2f} GiB",flush=True)
            if improved:print("Updated validation checkpoints: "+", ".join(improved),flush=True)
            if a.patience and bad>=a.patience:print(f"EARLY STOP at epoch {ep}; best epoch={best_ep}, best val PCC={best:.4f}");break
        for name,value in frozen_codes.items():
            if not torch.equal(value,dict(model.named_parameters())[name]):raise AssertionError(f"Frozen codebook changed: {name}")
        selections.write_records()
        print(f"FOLD {k}: validation metrics at each selected epoch",flush=True)
        for criterion,record in selections.records.items():
            selection_rows.append({"fold":k,"selection":criterion,"direction":record["direction"],"epoch":record["epoch"],
                                   **{"val_"+key:record["val"][key] for key in METRICS}})
            print(f"  {criterion} {record['direction']} ep={record['epoch']}: "+" ".join(f"{key.upper()}={record['val'][key]:.5f}" for key in METRICS),flush=True)
            if explicit and not a.validation_only:
                selected_ck=torch.load(fd/f"best_val_{criterion}.pt",map_location="cpu",weights_only=True)
                model.load_state_dict(selected_ck["model"])
                test_m,test_y,test_p=run(model,lte,dev,None,None,a.amp,micro_batch_size=a.micro_batch_size,amp_dtype=amp_dtype)
                (fd/f"test_metrics_selected_by_{criterion}.json").write_text(json.dumps(test_m,indent=2),encoding="utf-8")
                np.savez(fd/f"test_predictions_selected_by_{criterion}.npz",pdb=te["PDB"].astype(str).str.strip().to_numpy(),y_true=test_y,y_pred=test_p)
        pd.DataFrame(selection_rows).to_csv(out/"selection_fold_metrics.csv",index=False)
        (out/"selection_summary.json").write_text(json.dumps({"protocol":protocol,"validation_by_selection":summarize_selections(selection_rows)},indent=2),encoding="utf-8")
        if a.validation_only:
            del model,opt,sch,state,scaler,selections,ltr,lva,lte
            if torch.cuda.is_available():torch.cuda.empty_cache()
            continue
        if state is None:
            # Undefined PCC must not discard valid MSE/RMSE checkpoints.
            fallback=torch.load(fd/"best_val_mse.pt",map_location="cpu",weights_only=True)
            state=fallback["model"];best_ep=fallback["epoch"];best=float("nan")
            print("No finite validation PCC; legacy best_model.pt falls back to minimum MSE.")
        model.load_state_dict(state);m,y,p=run(model,lte,dev,None,None,a.amp,micro_batch_size=a.micro_batch_size,amp_dtype=amp_dtype);fd=out/f"fold_{k}";fd.mkdir(exist_ok=True);torch.save({"model":state,"model_args":vars(args),"train_args":vars(a),"best_epoch":best_ep,"best_val_pcc":best},fd/"best_model.pt");json.dump(hist,open(fd/"history.json","w"),indent=2);json.dump(m,open(fd/"test_metrics.json","w"),indent=2)
        ids=te["PDB"].astype(str).str.strip().tolist();np.savez(fd/"test_predictions.npz",pdb=np.asarray(ids,dtype=object),y_true=y,y_pred=p);rows.append({"fold":k,"best_epoch":best_ep,"best_val_pcc":best,"explicit_test":explicit,**m});oy+=y.tolist();op+=p.tolist();oids+=ids;of += [k]*len(y);print(f"EVAL(best epoch {best_ep}) PCC={m['pcc']:.4f} SCC={m['scc']:.4f} RMSE={m['rmse']:.4f} MAE={m['mae']:.4f}");del model,opt,sch
        if torch.cuda.is_available():torch.cuda.empty_cache()
    if a.validation_only:
        print("VALIDATION-ONLY selections saved:",out,flush=True)
        return
    rdf=pd.DataFrame(rows);rdf.to_csv(out/"fold_metrics.csv",index=False);summary={"protocol":protocol}
    for key in ("pcc","scc","rmse","mae"):
        v=rdf[key].to_numpy(float);summary[key]={"mean":float(np.nanmean(v)),"std":float(np.nanstd(v)),"values":v.tolist()}
    summary["oof_concatenated"]=metrics(oy,op);json.dump(summary,open(out/"summary.json","w"),indent=2);np.savez(out/"oof_predictions.npz",pdb=np.asarray(oids,dtype=object),fold=np.asarray(of),y_true=np.asarray(oy),y_pred=np.asarray(op));print(f"\n{len(a.folds)}-FOLD SUMMARY")
    for key in ("pcc","scc","rmse","mae"):
        s=summary[key];print(f"{key.upper():4s}: {s['mean']:.4f} ± {s['std']:.4f} {np.round(s['values'],4).tolist()}")
    print("OOF:",summary["oof_concatenated"])
    print("VALIDATION SUMMARY BY SELECTION (mean +/- std across folds)")
    for criterion,entry in summarize_selections(selection_rows).items():
        direction="min" if criterion in ("mse","rmse") else a.correlation_mode
        values=[]
        for key in METRICS:
            item=entry[key]
            values.append(f"{key.upper()}={item['mean']:.5f}+/-{item['std']:.5f}" if item["mean"] is not None else f"{key.upper()}=unavailable")
        print(f"  val {criterion} {direction}: "+" ".join(values))
    print("saved:",out)
if __name__=="__main__":main()
