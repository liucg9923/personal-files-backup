from pathlib import Path
import zipfile,xml.etree.ElementTree as E,json,re,hashlib,posixpath
root=Path(__file__).resolve().parent
p=root/'output/探究编译器与大模型对于语义保持的能力差距_受控实验更新版_v2.pptx'
d=json.loads((root/'source/summary.json').read_text())
ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
status={(x['model'],x['level']):x for x in d['summary']}
with zipfile.ZipFile(p) as z:
 slides=[E.fromstring(z.read(f'ppt/slides/slide{i}.xml')) for i in range(1,21)]
 def table(i):
  t=slides[i-1].find('.//a:tbl',ns);assert t is not None
  return [[''.join(n.text or '' for n in c.findall('.//a:t',ns)) for c in r.findall('a:tc',ns)] for r in t.findall('a:tr',ns)]
 def chart_root(i):
  rId=slides[i-1].find('.//c:chart',ns).attrib['{'+ns['r']+'}id']
  rel=E.fromstring(z.read(f'ppt/slides/_rels/slide{i}.xml.rels'))
  t=next(x.attrib['Target'] for x in rel if x.attrib['Id']==rId)
  part=t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join('ppt/slides',t))
  return E.fromstring(z.read(part))
 def values(i):
  return [[int(float(v.text)) for v in s.findall('.//c:val//c:pt/c:v',ns)] for s in chart_root(i).findall('.//c:ser',ns)]
 models=['opt','compiler-ftd','qwen','identity']
 expected=[[status[(m,'ALL')][k] for m in models] for k in ['verified','refuted']]
 expected.append([status[(m,'ALL')]['statuses'].get('invalid_ir',0) for m in models])
 assert values(8)==expected,(values(8),expected)
 assert all(sum(row[i] for row in values(8))==18 for i in range(4))
 assert values(9)==[[status[(m,'ALL')]['effective'] for m in models]]
 for ser,counts in zip(chart_root(8).findall('.//c:ser',ns),expected):
  labels=ser.find('c:dLbls',ns);assert labels is not None
  for point in labels.findall('c:dLbl',ns):
   i=int(point.find('c:idx',ns).attrib['val']);show=point.find('c:showVal',ns)
   assert show is not None and (show.attrib['val'] in ['1','true'])==(counts[i]>0)
 assert table(11)[1:]==[['源程序','0','0','0'],['Qwen 候选','0','0','1']]
 h=d['shared_hint_comparison']
 assert [r[2:] for r in table(12)[1:]]==[[str(x['verified']),str(x['effective'])] for x in h]
 for r,model in zip(table(13)[1:],['ftd','qwen']):
  app=json.loads((root/f'source/application-{model}.json').read_text())
  assert r[1:]==[str(app['accepted_model_candidates']),str(app['original_fallbacks']),str(app['verified'])+'/18',str(app['effective'])+'/9']
  assert app['accepted_model_candidates']+app['original_fallbacks']==app['n']==18
 expect=[]
 for m,label in [('compiler-ftd','FTD'),('qwen','Qwen')]:
  for level in ['L0','L1','L2']:
   a=status[(m,level)];expect.append([label+' '+level,str(a['syntax_valid']),str(a['verified']),str(a['refuted']),str(a['statuses'].get('invalid_ir',0)),str(a['effective'])])
 assert table(17)[1:]==expect
 for r,s in zip(table(18)[1:],d['development_contrasts']):
  assert r[2:]==[str(s['verified'])+'/6',str(s['refuted']),str(s['statuses'].get('format_error',0))]
 texts=[''.join(n.text or '' for n in s.findall('.//a:t',ns)) for s in slides]
 stale=['15/24','7/12','12/12','4/6 个优化','正式题 24 道','与语言和 CPU 无关','两轮各 48']
 assert not any(term in t for term in stale for t in texts)
 notes=[]
 for i in range(1,21):
  e=E.fromstring(z.read(f'ppt/notesSlides/notesSlide{i}.xml'))
  notes.append('\n'.join(x.text or '' for x in e.findall('.//a:t',ns)))
 assert all('来源与口径' in n for n in notes)
 total=sum(int(re.search(r'建议用时：(\d+) 秒',n).group(1)) for n in notes[:16])
 assert total==870
 report={'passed':True,'slide_count':20,'editable_charts':2,'editable_tables':11,'updated_notes':20,'main_seconds':total,'primary_and_stratified_counts_match_frozen_source':True,'hint_and_application_counts_match':True,'no_obsolete_main_results':True,'pptx_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
 (root/'content-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 print(json.dumps(report,ensure_ascii=False))
 urls=set(re.findall(r'https://[^\s<>]+','\n'.join(notes)))
 for f in z.namelist():
  if f.endswith('.rels'):
   for el in E.fromstring(z.read(f)):
    if el.attrib.get('TargetMode')=='External':urls.add(el.attrib['Target'])
 (root/'source/urls.json').write_text(json.dumps(sorted(urls)))

