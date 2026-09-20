from pathlib import Path
import subprocess,os,json,time,datetime
ROOT=Path('/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919')
OUT=ROOT/'validation_runs'
PYTHON='/data/lizongming/miniconda3/envs/dassl/bin/python'
UUID='GPU-031bd983-defc-3932-da25-068f698b4480'
os.environ.update(CUDA_VISIBLE_DEVICES=UUID,PYTHONDONTWRITEBYTECODE='1',PYTHONUNBUFFERED='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4')
os.chdir(ROOT)
status={'experiment':'initial_gpu_trial_not_convergence_claim','started':datetime.datetime.now().isoformat(),'physical_gpu_index':5,'gpu_uuid':UUID,'seed':42,'pretrain_epochs_per_stage':5,'downstream_epochs_per_fold':10,'datasets':['PRA201','PRA310'],'steps':[]}

def save():
 tmp=OUT/'initial_trial_status.tmp';tmp.write_text(json.dumps(status,indent=2));tmp.replace(OUT/'initial_trial_status.json')

def run(name,args):
 probe=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader'],text=True)
 if UUID in probe:raise RuntimeError('GPU acquired by another process between stages; not starting next step')
 step={'name':name,'command':[PYTHON,'-B',*args],'started':datetime.datetime.now().isoformat(),'sampled_peak_process_mib':0}
 status['steps'].append(step);save();start=time.monotonic()
 with (OUT/f'{name}.log').open('x') as f:
  child=subprocess.Popen(step['command'],stdout=f,stderr=subprocess.STDOUT)
  step['pid']=child.pid;save()
  while child.poll() is None:
   try:
    rows=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid,used_gpu_memory','--format=csv,noheader,nounits'],text=True)
    for line in rows.splitlines():
     gpu,pid,mem=[x.strip() for x in line.split(',')]
     if gpu==UUID and int(pid)==child.pid:
      step['sampled_peak_process_mib']=max(step['sampled_peak_process_mib'],int(mem));save()
   except Exception as e:
    step['monitor_note']=str(e)
   time.sleep(2)
  code=child.wait()
 step.update(returncode=code,seconds=round(time.monotonic()-start,2),finished=datetime.datetime.now().isoformat());save()
 if code:raise RuntimeError(f'{name} failed; see its log')

try:
 run('pretrain_all310_5ep',['pretrain_codebooks.py','--seed','42','--device','cuda:0','--epochs','5','--batch-size','2','--out-dir',str(OUT/'pretrain_all310_5ep')])
 for dataset in ['PRA201','PRA310']:
  name=f'{dataset.lower()}_5fold_10ep_amp'
  run(name,['train.py','--dataset',dataset,'--seed','42','--pretrained',str(OUT/'pretrain_all310_5ep/pretrained_codebooks.pt'),'--epochs','10','--patience','50','--batch-size','8','--eval-batch-size','8','--num-workers','2','--gpu','0','--out-dir',str(OUT/name)])
 status['result']='passed'
except Exception as e:
 status['result']='failed';status['error']=str(e)
finally:
 status['finished']=datetime.datetime.now().isoformat();save()
