#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CoPRA PDB -> rich protein/RNA tensors for hierarchical joint GA model."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from Bio.PDB import PDBParser
from scipy.spatial import cKDTree

from config import PRA310_CSV,PDB_DIR,PROCESSED_DIR
from constants import (
    AA3_TO_1,AA_TO_IDX,AA_UNK,CHI_DEFS,ProtPoint,
    SIDECHAIN_FUNCTIONAL_GROUPS,AROMATIC_NORMAL_ATOMS,PROTEIN_BACKBONE_NAMES,
    RNA_NAMES,RNA_TOKEN,RNAPoint,RNA_BASE_ATOMS,RNA_BASE_EDGE_ATOMS,RNA_BASE_NORMAL_ATOMS
)


def split_chains(x): return [s.strip() for s in str(x).split(",") if s.strip()]
def norm_name(x): return str(x).strip().replace("*","'")


def atom_map(res):
    a={}; heavy=[]
    for atom in res.get_atoms():
        n=norm_name(atom.get_name())
        xyz=np.asarray(atom.get_coord(),dtype=np.float32)
        if not np.isfinite(xyz).all(): continue
        a[n]=xyz
        el=(getattr(atom,"element","") or "").strip().upper()
        if el!="H" and not n.upper().startswith("H"): heavy.append(xyz)
    # Common aliases.
    if "O1P" in a and "OP1" not in a: a["OP1"]=a["O1P"]
    if "O2P" in a and "OP2" not in a: a["OP2"]=a["O2P"]
    if res.get_resname().strip().upper()=="MSE" and "SE" in a and "SD" not in a: a["SD"]=a["SE"]
    return a,(np.stack(heavy) if heavy else np.zeros((0,3),np.float32))


def dihedral(p0,p1,p2,p3):
    p0,p1,p2,p3=[np.asarray(x,dtype=np.float64) for x in (p0,p1,p2,p3)]
    b0=-(p1-p0); b1=p2-p1; b2=p3-p2
    n=np.linalg.norm(b1)
    if n<1e-8:return 0.0,False
    b1/=n; v=b0-np.dot(b0,b1)*b1; w=b2-np.dot(b2,b1)*b1
    if np.linalg.norm(v)<1e-8 or np.linalg.norm(w)<1e-8:return 0.0,False
    return float(np.arctan2(np.dot(np.cross(b1,v),w),np.dot(v,w))),True


def bonded(a,b,cut): return a is not None and b is not None and float(np.linalg.norm(a-b))<cut

def centroid(a,names,min_atoms=1):
    pts=[a[n] for n in names if n and n in a]
    if len(pts)<min_atoms:return np.zeros(3,np.float32),False
    return np.mean(np.stack(pts),axis=0).astype(np.float32),True

def normal_from_atoms(a,names):
    if not all(n in a for n in names):return np.zeros(3,np.float32),False
    p0,p1,p2=(a[n].astype(np.float64) for n in names)
    v=np.cross(p1-p0,p2-p0); n=np.linalg.norm(v)
    if n<1e-8:return np.zeros(3,np.float32),False
    return (v/n).astype(np.float32),True


def collect_protein(model,ids):
    cmap={str(c.id).strip():c for c in model.get_chains()};out=[]
    for cno,cid in enumerate(ids):
        if cid not in cmap: raise KeyError(f"protein chain {cid} missing; available={list(cmap)}")
        chain=[];ordinal=0
        for res in cmap[cid].get_residues():
            rn=res.get_resname().strip().upper(); a,h=atom_map(res)
            if not all(x in a for x in ("N","CA","C")): continue
            my=ordinal;ordinal+=1
            if len(h)==0: continue
            aa1=AA3_TO_1.get(rn,"X")
            chain.append({"aa":AA_TO_IDX.get(aa1,AA_UNK),"resname":rn,"atoms":a,"heavy":h,"chain_no":cno,"res_nb":my})
        if not chain: raise ValueError(f"no protein residues in chain {cid}")
        out.append(chain)
    return out


def protein_features(chain):
    L=len(chain)
    pos=np.zeros((L,8,3),np.float32);mask=np.zeros((L,8),bool)
    frame=np.zeros((L,3,3),np.float32);fmask=np.ones((L,3),bool)
    phi=np.zeros(L,np.float32);psi=np.zeros(L,np.float32);omg=np.zeros(L,np.float32)
    pm=np.zeros(L,bool);sm=np.zeros(L,bool);om=np.zeros(L,bool)
    chi=np.zeros((L,4),np.float32);cm=np.zeros((L,4),bool)
    scn=np.zeros((L,3),np.float32);scnm=np.zeros(L,bool)
    for i,r in enumerate(chain):
        a=r["atoms"];rn=r["resname"]
        # Backbone/basic points.
        for idx,name in [(ProtPoint.N,"N"),(ProtPoint.CA,"CA"),(ProtPoint.C,"C"),(ProtPoint.O,"O"),(ProtPoint.CB,"CB")]:
            if name in a:pos[i,int(idx)]=a[name];mask[i,int(idx)]=True
        frame[i,0]=a["CA"];frame[i,1]=a["C"];frame[i,2]=a["N"]
        # All heavy side-chain atoms -> SC_CENTER. Avoid duplicate MSE SE/SD alias.
        sk=[n for n in a if n not in PROTEIN_BACKBONE_NAMES and n!="SE" and not n.upper().startswith("H")]
        p,m=centroid(a,sk,1)
        if m:pos[i,int(ProtPoint.SC_CENTER)]=p;mask[i,int(ProtPoint.SC_CENTER)]=True
        groups=SIDECHAIN_FUNCTIONAL_GROUPS.get(rn,[(),()])
        for slot,g in zip((ProtPoint.SC_FUNC1,ProtPoint.SC_FUNC2),groups):
            p,m=centroid(a,g,1)
            if m:pos[i,int(slot)]=p;mask[i,int(slot)]=True
        n,m=normal_from_atoms(a,AROMATIC_NORMAL_ATOMS[rn]) if rn in AROMATIC_NORMAL_ATOMS else (np.zeros(3,np.float32),False)
        if m:scn[i]=n;scnm[i]=True
        # Backbone torsions.
        if i>0:
            pr=chain[i-1]["atoms"]
            if "C" in pr and bonded(pr["C"],a.get("N"),2.2): phi[i],pm[i]=dihedral(pr["C"],a["N"],a["CA"],a["C"])
        if i+1<L:
            nx=chain[i+1]["atoms"]
            if bonded(a.get("C"),nx.get("N"),2.2) and "CA" in nx:
                psi[i],sm[i]=dihedral(a["N"],a["CA"],a["C"],nx["N"])
                omg[i],om[i]=dihedral(a["CA"],a["C"],nx["N"],nx["CA"])
        for k,names in enumerate(CHI_DEFS.get(rn,[])[:4]):
            if all(x in a for x in names):chi[i,k],cm[i,k]=dihedral(*(a[x] for x in names))
    return {
        "aa":torch.tensor([r["aa"] for r in chain],dtype=torch.long),
        "pos_atoms":torch.from_numpy(pos).float(),"mask_atoms":torch.from_numpy(mask).bool(),
        "frame_pos":torch.from_numpy(frame).float(),"frame_mask":torch.from_numpy(fmask).bool(),
        "sc_normal":torch.from_numpy(scn).float(),"sc_normal_mask":torch.from_numpy(scnm).bool(),
        "phi":torch.from_numpy(phi).float(),"psi":torch.from_numpy(psi).float(),"omega":torch.from_numpy(omg).float(),
        "phi_mask":torch.from_numpy(pm).bool(),"psi_mask":torch.from_numpy(sm).bool(),"omega_mask":torch.from_numpy(om).bool(),
        "chi":torch.from_numpy(chi).float(),"chi_mask":torch.from_numpy(cm).bool(),
        "res_nb":torch.tensor([r["res_nb"] for r in chain],dtype=torch.long),
        "chain_nb":torch.tensor([r["chain_no"] for r in chain],dtype=torch.long),
        "mut_flag":torch.zeros(L,dtype=torch.long),
    }


def collect_rna(model,ids):
    cmap={str(c.id).strip():c for c in model.get_chains()};out=[]
    for cno,cid in enumerate(ids):
        if cid not in cmap: raise KeyError(f"RNA chain {cid} missing; available={list(cmap)}")
        chain=[];ordinal=0
        for res in cmap[cid].get_residues():
            a,h=atom_map(res);rn=res.get_resname().strip().upper();base=RNA_NAMES.get(rn,"X")
            if "C4'" not in a or ("N1" not in a and "N9" not in a): continue
            my=ordinal;ordinal+=1
            chain.append({"base":base,"purine":("N9" in a),"atoms":a,"heavy":h,"chain_no":cno,"res_nb":my})
        if not chain: raise ValueError(f"no RNA residues in chain {cid}")
        out.append(chain)
    return out


def rna_features(chain):
    L=len(chain)
    pos=np.zeros((L,8,3),np.float32);mask=np.zeros((L,8),bool)
    frame=np.zeros((L,3,3),np.float32);fmask=np.ones((L,3),bool)
    tor=np.zeros((L,7),np.float32);tm=np.zeros((L,7),bool)
    bn=np.zeros((L,3),np.float32);bnm=np.zeros(L,bool)
    for i,r in enumerate(chain):
        a=r["atoms"];base=r["base"];gly="N9" if r["purine"] else "N1"
        # Explicit phosphate/sugar/base points.
        for idx,name in [(RNAPoint.P,"P"),(RNAPoint.OP1,"OP1"),(RNAPoint.OP2,"OP2"),(RNAPoint.C4,"C4'"),(RNAPoint.C1,"C1'"),(RNAPoint.N,gly)]:
            if name in a:pos[i,int(idx)]=a[name];mask[i,int(idx)]=True
        p,m=centroid(a,RNA_BASE_ATOMS.get(base,()),3)
        if m:pos[i,int(RNAPoint.BASE_CENTER)]=p;mask[i,int(RNAPoint.BASE_CENTER)]=True
        p,m=centroid(a,RNA_BASE_EDGE_ATOMS.get(base,()),1)
        if m:pos[i,int(RNAPoint.BASE_EDGE)]=p;mask[i,int(RNAPoint.BASE_EDGE)]=True
        n,m=normal_from_atoms(a,RNA_BASE_NORMAL_ATOMS[base]) if base in RNA_BASE_NORMAL_ATOMS else (np.zeros(3,np.float32),False)
        if m:bn[i]=n;bnm[i]=True
        # Robust local frame: C4' anchor, prefer C1' as second point; fall back to P/imputed P.
        frame[i,0]=a["C4'"]
        if "C1'" in a: frame[i,1]=a["C1'"]
        elif "P" in a: frame[i,1]=a["P"]
        else: frame[i,1]=2.0*a["C4'"]-a[gly]
        frame[i,2]=a[gly]
        # Backbone + glycosidic torsions.
        if i>0:
            pr=chain[i-1]["atoms"]
            if "O3'" in pr and all(x in a for x in ("P","O5'","C5'")) and bonded(pr["O3'"],a["P"],2.6):
                tor[i,0],tm[i,0]=dihedral(pr["O3'"],a["P"],a["O5'"],a["C5'"])
        for col,names in [(1,("P","O5'","C5'","C4'")),(2,("O5'","C5'","C4'","C3'")),(3,("C5'","C4'","C3'","O3'"))]:
            if all(x in a for x in names):tor[i,col],tm[i,col]=dihedral(*(a[x] for x in names))
        if i+1<L:
            nx=chain[i+1]["atoms"]
            if "O3'" in a and "P" in nx and bonded(a["O3'"],nx["P"],2.6):
                if all(x in a for x in ("C4'","C3'","O3'")):tor[i,4],tm[i,4]=dihedral(a["C4'"],a["C3'"],a["O3'"],nx["P"])
                if all(x in a for x in ("C3'","O3'")) and "O5'" in nx:tor[i,5],tm[i,5]=dihedral(a["C3'"],a["O3'"],nx["P"],nx["O5'"])
        names=("O4'","C1'","N9","C4") if r["purine"] else ("O4'","C1'","N1","C2")
        if all(x in a for x in names):tor[i,6],tm[i,6]=dihedral(*(a[x] for x in names))
    return {
        "nt":torch.tensor([RNA_TOKEN.get(r["base"],5) for r in chain],dtype=torch.long),
        "pos_atoms":torch.from_numpy(pos).float(),"mask_atoms":torch.from_numpy(mask).bool(),
        "frame_pos":torch.from_numpy(frame).float(),"frame_mask":torch.from_numpy(fmask).bool(),
        "base_normal":torch.from_numpy(bn).float(),"base_normal_mask":torch.from_numpy(bnm).bool(),
        "torsion":torch.from_numpy(tor).float(),"torsion_mask":torch.from_numpy(tm).bool(),
        "res_nb":torch.tensor([r["res_nb"] for r in chain],dtype=torch.long),
        "chain_nb":torch.tensor([r["chain_no"] for r in chain],dtype=torch.long),
        "pair_map":torch.full((L,),-1,dtype=torch.long),"is_dna":torch.zeros(L,dtype=torch.long),
    }


def interface_select(pc,rc,n):
    pf=[r for c in pc for r in c];rf=[r for c in rc for r in c]
    pa=np.concatenate([r["heavy"] for r in pf]);ra=np.concatenate([r["heavy"] for r in rf])
    pt=cKDTree(pa);rt=cKDTree(ra);scores=[]
    for i,r in enumerate(pf):
        d,_=rt.query(r["heavy"],k=1);scores.append((float(np.min(d)),0,i))
    for i,r in enumerate(rf):
        d,_=pt.query(r["heavy"],k=1);scores.append((float(np.min(d)),1,i))
    scores.sort(key=lambda x:(x[0],x[1],x[2]));ch=scores[:min(int(n),len(scores))]
    kp={i for _,t,i in ch if t==0};kr={i for _,t,i in ch if t==1}
    if not kp:kp.add(min((x for x in scores if x[1]==0),key=lambda x:x[0])[2])
    if not kr:kr.add(min((x for x in scores if x[1]==1),key=lambda x:x[0])[2])
    pkeep=[[] for _ in pc];g=0
    for ci,c in enumerate(pc):
        for li in range(len(c)):
            if g in kp:pkeep[ci].append(li)
            g+=1
    rkeep=[[] for _ in rc];g=0
    for ci,c in enumerate(rc):
        for li in range(len(c)):
            if g in kr:rkeep[ci].append(li)
            g+=1
    return pkeep,rkeep,{"n_selected_total":sum(map(len,pkeep))+sum(map(len,rkeep)),"n_selected_protein":sum(map(len,pkeep)),"n_selected_rna":sum(map(len,rkeep)),"max_cross_heavyatom_dist":max(x[0] for x in ch) if ch else float("nan")}


def subset(feats,keeps):
    out={}
    for k in feats[0]:
        xs=[]
        for f,ids in zip(feats,keeps):
            if ids:xs.append(f[k].index_select(0,torch.tensor(ids,dtype=torch.long)))
        if not xs:raise ValueError(f"no selected nodes for {k}")
        out[k]=torch.cat(xs)
    return out


def center(p,r):
    anchors=torch.cat([p["frame_pos"][:,0],r["frame_pos"][:,0]],dim=0);ctr=anchors.mean(0)
    p["pos_atoms"]-=ctr;p["frame_pos"]-=ctr;r["pos_atoms"]-=ctr;r["frame_pos"]-=ctr
    return ctr


def build(pp,pid,pids,rids,patch):
    model=next(PDBParser(QUIET=True).get_structure(pid,str(pp)).get_models())
    pc=collect_protein(model,pids);rc=collect_rna(model,rids)
    pf=[protein_features(c) for c in pc];rf=[rna_features(c) for c in rc]
    pk,rk,meta=interface_select(pc,rc,patch);p=subset(pf,pk);r=subset(rf,rk);ctr=center(p,r)
    meta.update({"pdb":pid,"protein_chains":pids,"rna_chains":rids,"patch_size":patch,"center":ctr.tolist(),"feature_schema":"rich8_branch_then_joint_v1"})
    return {"pdb":pid,"protein":p,"rna":r,"meta":meta}


def locate(root,pid):
    for n in (f"{pid}.pdb",f"{pid.lower()}.pdb",f"{pid.upper()}.pdb"):
        p=root/n
        if p.exists():return p
    return None


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--csv",default=str(PRA310_CSV));ap.add_argument("--pdb-dir",default=str(PDB_DIR));ap.add_argument("--out-dir",default=str(PROCESSED_DIR));ap.add_argument("--patch-size",type=int,default=256);ap.add_argument("--overwrite",action="store_true");a=ap.parse_args()
    df=pd.read_csv(a.csv)
    for c in ("PDB","Protein chains","RNA chains"):
        if c not in df.columns:raise KeyError(f"missing {c}; {df.columns.tolist()}")
    out=Path(a.out_dir);out.mkdir(parents=True,exist_ok=True);root=Path(a.pdb_dir);stats=[];fails=[];ok=0
    for _,row in df.iterrows():
        pid=str(row["PDB"]).strip();dst=out/f"{pid}.pt"
        if dst.exists() and not a.overwrite:
            b=torch.load(dst,map_location="cpu",weights_only=False)
            if b.get("meta",{}).get("feature_schema")!="rich8_branch_then_joint_v1":
                raise RuntimeError(f"{dst} is an old incompatible tensor. Use --overwrite or the new rich output directory.")
            stats.append(b["meta"]);ok+=1;continue
        pp=locate(root,pid)
        if pp is None:fails.append((pid,"PDB not found"));print("[FAIL]",pid,"PDB not found");continue
        try:
            b=build(pp,pid,split_chains(row["Protein chains"]),split_chains(row["RNA chains"]),a.patch_size);torch.save(b,dst);stats.append(b["meta"]);ok+=1
            m=b["meta"];print(f"[{ok:03d}/{len(df)}] {pid}: total={m['n_selected_total']} P={m['n_selected_protein']} R={m['n_selected_rna']} edge={m['max_cross_heavyatom_dist']:.2f}A")
        except Exception as e:fails.append((pid,repr(e)));print("[FAIL]",pid,e)
    if stats:pd.DataFrame(stats).to_csv(out/"preprocess_stats.csv",index=False)
    if fails:
        with open(out/"failed.tsv","w") as f:
            for x,y in fails:f.write(f"{x}\t{y}\n")
    print(f"DONE ok={ok} failed={len(fails)} out={out}")

if __name__=="__main__":main()
