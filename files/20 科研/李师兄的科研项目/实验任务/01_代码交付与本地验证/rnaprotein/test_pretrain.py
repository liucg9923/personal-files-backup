"""Scientific invariants and a runnable three-stage -> affinity smoke test."""
import copy
import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch
from torch.nn import functional as F
from dataset import alloc_p, alloc_r
from model import PRAHierarchicalJointRegressor
from pretrain_tasks import (StructureDataset, ReconstructionHeads, corrupt_batch, set_stage,
                            pretrain_step, encode_corrupted, branch_loss, complex_loss)
from pretrain_io import FORMAT, backbone_state, apply_backbone, load_for_finetuning
from vq import VectorQuantizer, usage_statistics


def args():
    return Namespace(node_feat_dim=16, pair_feat_dim=8, joint_pair_feat_dim=8,
                     branch_layers=1, joint_layers=1, cutoff=15., knn=3,
                     codebook_size=8, vq_normalize=True)


@pytest.fixture(autouse=True)
def deterministic():
    torch.set_num_threads(2)
    torch.manual_seed(7)


def batches():
    p, r = alloc_p(2, 7), alloc_r(2, 6)
    for kind, b, lengths in (("protein", p, [5, 7]), ("rna", r, [4, 6])):
        for i, n in enumerate(lengths):
            centers = torch.randn(n, 3) * 3 + (2 if kind == "rna" else 0)
            frame = torch.stack((centers, centers + torch.tensor([1., 0, 0]), centers + torch.tensor([0., 1, 0])), 1)
            b["frame_pos"][i, :n] = frame
            b["frame_mask"][i, :n] = True
            b["pos_atoms"][i, :n] = centers[:, None] + torch.randn(n, 8, 3)
            b["pos_atoms"][i, :n, 1 if kind == "protein" else 3] = centers
            b["mask_atoms"][i, :n] = True
            b["res_nb"][i, :n] = torch.arange(n)
            if kind == "protein":
                b["aa"][i, :n] = torch.arange(n) % 20
                for k in ("phi", "psi", "omega", "chi"):
                    b[k][i, :n] = torch.randn_like(b[k][i, :n])
                    b[k + "_mask"][i, :n] = True
            else:
                b["nt"][i, :n] = torch.arange(n) % 5
                b["torsion"][i, :n] = torch.randn(n, 7)
                b["torsion_mask"][i, :n] = True
    return p, r


def test_vq_excludes_padding_and_routes_gradients():
    vq = VectorQuantizer(4, 6, normalize=True)
    z = torch.randn(2, 3, 4, requires_grad=True)
    mask = torch.tensor([[True, True, False], [True, False, False]])
    q, ids, loss = vq(z, mask, straight_through=False)
    assert (ids[~mask] == -1).all() and (q[~mask] == 0).all()
    (q[mask] * torch.arange(4.)).sum().backward()
    assert vq.codebook.grad.abs().sum() > 0 and z.grad is None
    vq.zero_grad()
    vq.requires_grad_(False)
    out = vq(z, mask)[0]
    out.sum().backward()
    assert z.grad[mask].abs().sum() > 0 and (z.grad[~mask] == 0).all()
    assert vq.codebook.grad is None
    changed = z.detach().clone()
    changed[~mask] = 99999
    q2, ids2, loss2 = vq(changed, mask)
    assert torch.equal(ids, ids2)
    assert torch.allclose(loss, loss2)


def test_empty_vq_and_nondefault_wrapper_shape():
    from vq_models import ProteinCodebook, RNACodebook, ComplexCodebook
    for cls in (ProteinCodebook, RNACodebook, ComplexCodebook):
        wrapper = cls(dim=7, size=11)
        assert wrapper(torch.rand(1, 3, 7))[0].shape == (1, 3, 7)
        assert wrapper.vq.codebook.shape == (11, 7)
    vq = VectorQuantizer(4, 6)
    q, ids, loss = vq(torch.zeros(1, 2, 4), torch.zeros(1, 2, dtype=torch.bool))
    assert q.sum() == 0 and (ids == -1).all() and loss == 0
    loss.backward()


def test_commitment_formula():
    vq = VectorQuantizer(2, 1, commitment=.25)
    with torch.no_grad():vq.codebook[:] = torch.tensor([[2., 3.]])
    z = torch.tensor([[[1., 1.]]], requires_grad=True)
    loss = vq(z)[2]
    loss.backward()
    assert torch.allclose(vq.codebook.grad, torch.tensor([[1., 2.]]))
    assert torch.allclose(z.grad, torch.tensor([[[-.25, -.5]]]))


@pytest.mark.parametrize("kind", ["protein", "rna"])
def test_masking_clones_and_hides_all_selected_channels(kind):
    p, r = batches()
    clean = p if kind == "protein" else r
    original = copy.deepcopy(clean)
    selected = torch.zeros_like(clean["frame_mask"][:, :, 0]);selected[:, 1] = True
    torch.manual_seed(3)
    hidden, _ = corrupt_batch(clean, kind, selected=selected)
    assert all(torch.equal(clean[k], original[k]) for k in clean)
    assert torch.equal(hidden["pretrain_mask"], selected)
    assert (hidden["frame_mask"][selected]).all()
    type_key = "aa" if kind == "protein" else "nt"
    assert (hidden[type_key][selected] == (20 if kind == "protein" else 5)).all()
    keys = ("phi", "psi", "omega", "chi", "sc_normal", "mut_flag") if kind == "protein" else ("torsion", "base_normal", "is_dna")
    for k in keys:assert (hidden[k][selected] == 0).all()
    assert (hidden["mask_atoms"][selected].sum(-1) == 1).all()
    assert not torch.equal(hidden["frame_pos"][selected], clean["frame_pos"][selected])
    # Changing hidden raw type, angle, masks and frame orientation cannot alter input.
    changed = copy.deepcopy(clean)
    changed[type_key][selected] = 3
    for k in keys:changed[k][selected] = 1
    changed["frame_pos"][:, :, 1:][selected] += 30
    changed["pos_atoms"][selected] += 40
    changed["mask_atoms"][selected] = False
    for k in (("phi_mask", "psi_mask", "omega_mask", "chi_mask", "sc_normal_mask") if kind == "protein" else ("torsion_mask", "base_normal_mask")):
        changed[k][selected] = False
    torch.manual_seed(3)
    hidden2, _ = corrupt_batch(changed, kind, selected=selected)
    assert all(torch.equal(hidden[k], hidden2[k]) for k in hidden)
    model = PRAHierarchicalJointRegressor(args())
    encoder = model.protein_encoder if kind == "protein" else model.rna_encoder
    pair = encoder.pair(hidden)
    both = selected[:, :, None] | selected[:, None, :]
    assert (pair[both] == 0).all()
    assert torch.isfinite(encoder(hidden)).all()


@pytest.mark.parametrize("stage", ["protein", "rna", "complex"])
def test_reconstruction_updates_only_current_codebook_and_heads(stage):
    p, r = batches()
    model = PRAHierarchicalJointRegressor(args())
    heads = ReconstructionHeads(16, 8)
    params = set_stage(model, heads, stage)
    before = {k:v.clone() for k,v in model.state_dict().items()}
    opt = torch.optim.Adam(params, lr=.01)
    # Zero VQ weight: demonstrate reconstruction itself can train the codebook.
    loss, stats, ids, features = pretrain_step(model, heads, stage, p, r, vq_weight=0)
    assert np.isfinite(stats["loss"])
    loss.backward()
    for name, param in model.named_parameters():
        if name == stage + "_vq.codebook":
            assert param.grad is not None and param.grad.abs().sum() > 0
        else:
            assert param.grad is None
    opt.step()
    for name, value in model.state_dict().items():
        assert torch.equal(value, before[name]) == (name != stage + "_vq.codebook")


def test_target_masks_and_periodic_angles():
    p, _ = batches()
    heads = ReconstructionHeads(16)
    q = torch.randn(2, 7, 16)
    selected = torch.zeros(2, 7, dtype=torch.bool);selected[0, 1] = True
    l1, _ = branch_loss(heads, "protein", q, p, selected)
    changed = copy.deepcopy(p)
    for k in ("phi", "psi", "omega", "chi"):changed[k][0, 1] += 2 * torch.pi
    l2, _ = branch_loss(heads, "protein", q, changed, selected)
    assert torch.allclose(l1, l2, atol=1e-6)
    for k in ("phi_mask", "psi_mask", "omega_mask", "chi_mask"):p[k][:] = False
    _, stats = branch_loss(heads, "protein", q, p, selected)
    assert stats["angle_targets"] == 0 and stats["angle_loss"] == 0


def test_complex_targets_use_clean_anchors_and_masked_pairs_only():
    p, r = batches()
    q = torch.randn(2, 13, 16, requires_grad=True)
    heads = ReconstructionHeads(16)
    sp, sr = torch.zeros(2, 7, dtype=torch.bool), torch.zeros(2, 6, dtype=torch.bool)
    sp[0, 0] = True; sr[1, 0] = True
    _, stats = complex_loss(heads, q, p, r, (sp, sr), max_pairs=0)
    assert stats["distance_targets"] == 4 + 7
    with pytest.raises(ValueError):complex_loss(heads, q, p, r, (sp & False, sr & False))


def test_initialization_reset_and_usage():
    vq = VectorQuantizer(4, 4, normalize=True)
    features = torch.eye(4).repeat(8, 1)
    vq.initialize(features)
    assert torch.isfinite(vq.codebook).all()
    opt = torch.optim.Adam(vq.parameters())
    vq(features[None], straight_through=False)[0].sum().backward();opt.step()
    before = vq.codebook.detach().clone()
    dead = torch.tensor([False, True, False, True])
    assert vq.reset_dead(dead, features, opt) == 2
    assert torch.equal(vq.codebook[~dead], before[~dead])
    assert (opt.state[vq.codebook]["exp_avg"][dead] == 0).all()
    stats = usage_statistics(torch.tensor([10, 10, 0, 0]))
    assert stats["active_codes"] == 2 and stats["perplexity"] == pytest.approx(2.)


def checkpoint_for(model, stages=("protein", "rna", "complex")):
    return {"format": FORMAT, "model_args": model.model_args,
            "backbone_state": backbone_state(model), "completed_stages": list(stages),
            "protocol": {"scope": "test_fixture"}}


def test_checkpoint_preserves_initialization_and_freezes_codes(tmp_path):
    model = PRAHierarchicalJointRegressor(args())
    path = tmp_path / "codebooks.pt";torch.save(checkpoint_for(model), path)
    target = PRAHierarchicalJointRegressor(args())
    head_before = copy.deepcopy(target.head.state_dict())
    load_for_finetuning(target, path)
    for k, v in backbone_state(model).items():assert torch.equal(v, target.state_dict()[k])
    for k, v in head_before.items():assert torch.equal(v, target.head.state_dict()[k])
    codes = {k:p.clone() for k,p in target.named_parameters() if "_vq." in k}
    p, r = batches()
    opt = torch.optim.Adam(target.trainable_parameters())
    F.mse_loss(target(p, r), torch.tensor([-3., -7.])).backward()
    for name in ("protein_encoder", "rna_encoder", "joint_ga", "joint_input_projection"):
        assert sum(float(p.grad.abs().sum()) for p in getattr(target, name).parameters() if p.grad is not None) > 0
    assert all(p.grad is None for n,p in target.named_parameters() if "_vq." in n)
    opt.step()
    assert all(torch.equal(p, codes[n]) for n,p in target.named_parameters() if n in codes)


def test_incomplete_mismatched_and_corrupt_checkpoints_rejected(tmp_path):
    model = PRAHierarchicalJointRegressor(args())
    ck = checkpoint_for(model, ("protein",))
    path = tmp_path / "partial.pt";torch.save(ck, path)
    with pytest.raises(ValueError, match="all three"):load_for_finetuning(model, path)
    ck = checkpoint_for(model);ck["model_args"] = dict(ck["model_args"], vq_normalize=False)
    with pytest.raises(ValueError, match="configuration"):apply_backbone(model, ck)
    ck = checkpoint_for(model);ck["backbone_state"].pop(next(iter(ck["backbone_state"])))
    with pytest.raises(ValueError, match="keys"):apply_backbone(model, ck)


def synthetic_data(root):
    p, r = batches()
    rows = []
    for i in range(6):
        pp = {k:v[1].clone() for k,v in p.items()}
        rr = {k:v[1].clone() for k,v in r.items()}
        pp["aa"] = (pp["aa"] + i) % 20
        rr["frame_pos"] += i * .8
        rr["pos_atoms"] += i * .8
        pid = f"fixture_{i}"
        torch.save({"protein":pp,"rna":rr,"meta":{"feature_schema":"rich8_branch_then_joint_v1"}}, root/f"{pid}.pt")
        rows.append({"PDB":pid,"dG":float(-3-i),"fold_0":"train" if i<3 else "val"})
    csv=root/"fixture.csv";pd.DataFrame(rows).to_csv(csv,index=False)
    return csv


def test_structure_dataset_never_requires_affinity_labels(tmp_path):
    csv = synthetic_data(tmp_path)
    frame = pd.read_csv(csv)[["PDB"]]
    frame.to_csv(csv,index=False)
    ds = StructureDataset(csv,tmp_path)
    assert len(ds) == 6 and ds[0][2] == 0.0
    pd.concat([frame,frame.iloc[:1]]).to_csv(csv,index=False)
    with pytest.raises(ValueError,match="unique"):StructureDataset(csv,tmp_path)


def test_cli_end_to_end(tmp_path):
    csv = synthetic_data(tmp_path)
    source = Path(__file__).resolve().parent
    pre = tmp_path/"pre"; fine=tmp_path/"fine"
    command=[sys.executable,str(source/"pretrain_codebooks.py"),"--csv",str(csv),"--processed-dir",str(tmp_path),
             "--out-dir",str(pre),"--device","cpu","--epochs","2","--batch-size","2","--init-batches","1",
             "--codebook-size","8","--node-feat-dim","16","--pair-feat-dim","8","--joint-pair-feat-dim","8",
             "--branch-layers","1","--joint-layers","1","--distance-bins","8","--threads","2"]
    result=subprocess.run(command,capture_output=True,text=True,timeout=90)
    assert result.returncode==0,result.stdout+result.stderr
    checkpoint=pre/"pretrained_codebooks.pt"
    history=[json.loads(l) for l in (pre/"history.jsonl").read_text().splitlines()]
    assert len(history)==6 and all(r["structures_seen"]==6 for r in history)
    command=[sys.executable,str(source/"train.py"),"--csv",str(csv),"--processed-dir",str(tmp_path),
             "--out-dir",str(fine),"--pretrained",str(checkpoint),"--folds","0","--epochs","1",
             "--batch-size","2","--eval-batch-size","2","--num-workers","0","--no-amp","--threads","2"]
    result=subprocess.run(command,capture_output=True,text=True,timeout=90)
    assert result.returncode==0,result.stdout+result.stderr
    summary=json.loads((fine/"summary.json").read_text())
    assert len(summary["pcc"]["values"])==1
    trained=torch.load(fine/"fold_0/best_model.pt",weights_only=True)
    original=torch.load(checkpoint,weights_only=True)
    for k,v in original["backbone_state"].items():
        if "_vq.codebook" in k:assert torch.equal(v,trained["model"][k])
    assert trained["model_args"]["vq_normalize"] is True
    assert trained["model_args"]["node_feat_dim"]==16
    # Refuse accidental overwrite of a prior run.
    again=subprocess.run(command,capture_output=True,text=True,timeout=30)
    assert again.returncode!=0 and "not empty" in again.stderr


def test_separate_stage_entrypoints_and_missing_branches(tmp_path):
    csv = synthetic_data(tmp_path)
    source = Path(__file__).resolve().parent
    common = ["--csv", str(csv), "--processed-dir", str(tmp_path), "--device", "cpu",
              "--epochs", "1", "--batch-size", "2", "--init-batches", "1", "--threads", "2",
              "--codebook-size", "8", "--node-feat-dim", "16", "--pair-feat-dim", "8",
              "--joint-pair-feat-dim", "8", "--branch-layers", "1", "--joint-layers", "1"]
    last = None
    for stage in ("protein", "rna", "complex"):
        out = tmp_path / stage
        command = [sys.executable, str(source / f"pretrain/train_{stage}_vq.py"), *common, "--out-dir", str(out)]
        if last:command += ["--input-checkpoint", str(last)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=90)
        assert result.returncode == 0, result.stdout + result.stderr
        last = out / f"{stage}.pt"
    final = torch.load(tmp_path / "complex/pretrained_codebooks.pt", weights_only=True)
    assert final["completed_stages"] == ["protein", "rna", "complex"]
    assert final["frozen_backbone_verified"] is True
    pck = torch.load(tmp_path / "protein/protein.pt", weights_only=True)
    assert final["protocol"]["features_sha256"] == pck["protocol"]["features_sha256"]
    for k,v in pck["backbone_state"].items():
        if "_vq." not in k or k.startswith("protein_vq."):
            assert torch.equal(v, final["backbone_state"][k])
    command = [sys.executable, str(source / "pretrain/train_complex_vq.py"), *common,
               "--input-checkpoint", str(tmp_path / "protein/protein.pt"), "--out-dir", str(tmp_path / "bad")]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0 and "requires completed protein AND RNA" in result.stderr


def test_full_model_ignores_padding_values():
    p, r = batches()
    model = PRAHierarchicalJointRegressor(args()).eval()
    with torch.no_grad():
        a = model(p, r)
        pp, rr = copy.deepcopy(p), copy.deepcopy(r)
        for b in (pp, rr):
            invalid = ~b["frame_mask"][:, :, 0]
            b["pos_atoms"][invalid] = 5000
            b["frame_pos"][invalid] = 5000
        b = model(pp, rr)
    assert torch.allclose(a, b, atol=1e-6)
