from pathlib import Path
import subprocess,sys,os,json,time,datetime,hashlib
ROOT=Path('/data/lizongming/DeepRSMA/CoPRA_data/rnaprotein_vq_pretrain_20260919')
OUT=ROOT/'validation_runs'
PYTHON='/data/lizongming/miniconda3/envs/dassl/bin/python'
UUID='GPU-031bd983-defc-3932-da25-068f698b4480'
os.environ.update(CUDA_VISIBLE_DEVICES=UUID,PYTHONDONTWRITEBYTECODE='1',PYTHONUNBUFFERED='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4')
os.chdir(ROOT)
status={'started':datetime.datetime.now().isoformat(),'physical_gpu_index':5,'gpu_uuid':UUID,'seed':42,'steps':[]}

def save():
 (OUT/'gpu_smoke_status.json').write_text(json.dumps(status,indent=2))

def run(name,args):
 step={'name':name,'command':[PYTHON,'-B',*args],'started':datetime.datetime.now().isoformat()}
 status['steps'].append(step);save();start=time.monotonic()
 with (OUT/f'{name}.log').open('x') as f:
  result=subprocess.run(step['command'],stdout=f,stderr=subprocess.STDOUT)
 step.update(returncode=result.returncode,seconds=round(time.monotonic()-start,2),finished=datetime.datetime.now().isoformat());save()
 if result.returncode:raise RuntimeError(f'{name} failed; see its log')

try:
 probe=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader'],text=True)
 if UUID in probe:raise RuntimeError('Selected GPU now has compute processes; refusing to share automatically')
 run('gpu_environment',['-c','import torch,sys,json; assert torch.cuda.is_available(); x=torch.ones(16,device="cuda:0"); print(json.dumps({"python":sys.version,"torch":torch.__version__,"cuda_runtime":torch.version.cuda,"device":torch.cuda.get_device_name(0),"visible_devices":torch.cuda.device_count(),"allocation_sum":float(x.sum())}))'])
 run('gpu_pretrain_smoke',['pretrain_codebooks.py','--seed','42','--device','cuda:0','--epochs','2','--max-samples','6','--batch-size','2','--init-batches','2','--max-pairs','256','--out-dir',str(OUT/'gpu_pretrain_smoke')])
 run('gpu_downstream_amp_smoke',['train.py','--dataset','PRA201','--seed','42','--pretrained',str(OUT/'gpu_pretrain_smoke/pretrained_codebooks.pt'),'--folds','0','--epochs','2','--max-train-batches','2','--batch-size','2','--eval-batch-size','2','--num-workers','0','--gpu','0','--out-dir',str(OUT/'gpu_downstream_amp_smoke')])
 status['result']='passed'
except Exception as e:
 status['result']='failed';status['error']=str(e)
finally:
 status['finished']=datetime.datetime.now().isoformat();save()
