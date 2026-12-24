"""Local reproduction wrapper. See README for the three supported commands."""
import sys
if not sys.flags.isolated or not sys.flags.no_site:
 import subprocess
 sys.exit(subprocess.call([sys.executable,'-I','-B','-S','-X','utf8',*sys.argv]))
from pathlib import Path
import datetime as dt,platform,subprocess,hashlib,csv,gzip,json,shutil,argparse,os
P=Path(__file__).resolve().parent
def now():return dt.datetime.now().astimezone().isoformat()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def get(q):return json.loads(q.read_bytes())
def save(q,data):
 with q.open('x',encoding='utf8')as f:json.dump(data,f,indent=2,ensure_ascii=False)
def rows(q):
 with q.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sheet(q,head,data):
 with q.open('x',encoding='utf8',newline='')as f:
  writer=csv.writer(f,lineterminator='\n');writer.writerow(head.split());writer.writerows(data)
def logical(f):
 data=gzip.decompress(f.read_bytes())if f.suffix=='.gz'else f.read_bytes()
 if f.name.endswith('.json'):return json.loads(data)
 if f.suffix in ['.events','.answers','.jsonl']:return [json.loads(x)for x in data.splitlines()]
 return data
def call(folder,*args):
 cmd=[sys.executable,'-I','-B','-S','-X','utf8',*map(str,args)]
 step=dict(start=now(),working_directory=str(folder),command=cmd);log['steps'].append(step)
 proc=subprocess.run(cmd,cwd=folder,capture_output=True,encoding='utf8',errors='replace')
 step.update(finish=now(),exit=proc.returncode,stdout=proc.stdout,stderr=proc.stderr)
 if proc.returncode:raise RuntimeError((str(args[0]),proc.returncode,proc.stderr[-450:]))
def equal(actual,expected):
 same=sha(actual)==sha(expected)
 if not same and expected.name=='seal.json' and expected.parent.parent==P/'data/G':
  # Each digest must authenticate its own model. Object order can change in gap_reach.
  def validated(q):
   v=get(q)
   model=q.with_name('model.json')
   if v.pop('model')!=sha(model):raise ValueError(('invalid model seal',q))
   return (v,get(model))
  if validated(actual)==validated(expected):
   checked.append([expected.relative_to(P).as_posix(),'own digest and full model',sha(actual)])
   return
 if not same and logical(actual)!=logical(expected):
  diff.append([str(expected.relative_to(P)),sha(expected),sha(actual)])
  raise ValueError(('artifact disagreement',actual))
 checked.append([str(expected.relative_to(P)).replace('\\','/'),'byte'if same else 'content',sha(actual)])
def integrity():
 lines=(P/'SHA256SUMS').read_text(encoding='utf8').splitlines()
 paths=set()
 for line in lines:
  token,name=line.split('  ',1)
  if name.casefold()in paths or not (P/name).resolve().is_relative_to(P):raise ValueError(name)
  paths.add(name.casefold())
  if not (P/name).is_file() or sha(P/name)!=token:
   diff.append([name,token,sha(P/name)if (P/name).is_file() else 'absent'])
 static={p.relative_to(P).as_posix().casefold() for name in ['checks','data','docs','environment','expected','figures','models','src','tables'] for p in (P/name).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
 static|={n.casefold()for n in ['run.py','README.md','coverage.csv','Supplementary_Methods.md','.gitattributes','.gitignore']}
 if paths!=static:diff.append(['inventory',sorted(static-paths),sorted(paths-static)])
 log['manifest_files']=len(lines)
 if diff:raise ValueError('release integrity')
def full_g():
 root=D/'G';allfiles=sorted((P/'models/G').glob('*.json'))
 if demo:allfiles=[p for p in allfiles if p.stem.startswith('n_') and '_alias_'in p.stem]
 for stage in ['build','eval','compare']:
  for inp in allfiles:
   dest=root/inp.stem
   path=inp if stage=='build' else dest/'model.json'
   call(P,'src/common/'+stage+'.py',path,dest,*([P/'expected/ports']if stage=='compare'else []))
   if stage=='build':
    seal=get(dest/'seal.json')
    if sha(dest/'model.json')!=seal['model']or sha(inp)!=seal['input']or seal['reads']!=[inp.name]:raise ValueError(inp)
  if stage=='build':log['G_sealed']=now()
  if stage=='eval':log['G_evaluated']=now()
 for inp in allfiles:
  old=P/'data/G'/inp.stem
  for q in sorted(old.iterdir()):equal(root/inp.stem/q.name,q)
 return root
def main():
 if not __debug__:raise RuntimeError('assertions required')
 if mode=='verify':integrity()
 if mode=='verify':G=P/'data/G'
 else:G=full_g()
 ctrl=D if demo else D/'control'
 # The control reporting program requires a path that does not exist yet.
 tmp=D/'control_analysis' if demo else ctrl
 call(P,'src/control.py',G,tmp)
 if demo:
  for q in tmp.iterdir():q.rename(ctrl/q.name)
  tmp.rmdir()
 cc=get(ctrl/'control_summary.json')
 log['control']={k:cc[k]for k in ('wiring_changes','state_keys_checked','candidate_keys_checked','FC2_cutsets')}
 for name in ('cutsets_common.csv','cutsets_added.csv','cutsets_removed.csv','port_examples.csv','state_differences.csv.gz','figure14.csv'):
  equal(ctrl/name,P/'figures/control'/name)
 for name in ('reference_gates.csv.gz','FC1_exact_minima.csv','FC2_exact_minima.csv'):
  equal(ctrl/name,P/'data/control'/name)
 if not demo:
  equal(ctrl/'open_FC1_add_P4.csv',P/'data/control/open_FC1_add_P4.csv')
  equal(ctrl/'table12.csv',P/'tables/table12.csv')
  equal(ctrl/'control_summary.json',P/'data/control/control_summary.json')
  call(P,'src/records.py',G,D/'records')
  for path,reference in [('table13.csv','tables/table13.csv'),('per_model.csv','tables/per_model.csv'),('branch_deletion.csv','data/branches.csv'),('literal_relaxation.csv','data/relax.csv'),('stage_supplement.csv','data/stage_supplement.csv'),('metrics.json','expected/metrics.json')]:
   equal(D/'records'/path,P/reference)
  log['G_records']=get(D/'records/metrics.json')
  call(P,'src/knowledge/run.py',mode,D/'K')
  log['K']=get(D/'K/run.json')['recalculated']
  call(P,'src/five.py',D/'K' if mode=='reproduce'else P/'data/K',D/'R')
  for q in (P/'data/R').glob('*.json'):equal(D/'R'/q.name,q)
  log['five_models']=get(D/'R/totals.json')
  J=P/'data/J'
  if mode=='reproduce':
   stage=D/'joint_stage';stage.mkdir()
   for q in (P/'src/joint').glob('*.py'):shutil.copyfile(q,stage/q.name)
   for q,name in [('public','public'),('requests','requests'),('answer_plans','private')]:shutil.copytree(P/'models/J'/q,stage/name)
   J=D/'J'
   call(stage,'joint.py',J);call(stage,'properties.py',J)
   for f in sorted((P/'data/J').rglob('*')):
    if f.is_file():equal(J/f.relative_to(P/'data/J'),f)
  C=D/'joint_check'
  call(P,'src/joint/forward.py',C)
  equal(C/'reference.json',P/'expected/J/reference.json')
  call(P,'src/joint/compare.py',J,C)
  equal(C/'check_summary.json',P/'expected/J/check_summary.json')
  for q in sorted((P/'data/J_check').glob('*.csv')):equal(C/q.name,q)
  log['three_models']=get(C/'check_summary.json')['counters']
  call(P,'src/observations.py',G,J,C,D/'R',D/'slices')
  for q in sorted((D/'slices').glob('*')):equal(q,P/('figures' if q.name.startswith('figure')else 'tables')/q.name)
  call(P,'src/hydro/run.py',mode,G,D/'hydro')
  for n in ('05','06','07'):equal(D/'hydro'/('table'+n+'.csv'),P/'tables'/('table'+n+'.csv'))
  log['supply']=get(D/'hydro/summary.json')
 if mode!='verify':integrity()
 ids=[u.name for u in sorted(G.iterdir())if (u/'model.json').is_file()]
 status='ARCHIVE_ONLY'if mode=='verify'else 'REPRODUCED'
 sheet(D/'models.csv','model_id status rows relations key',[[i,status,get(G/i/'audit.json')['domain'],len(get(G/i/'model.json')['Q']),'exact assignment']for i in ids])
 log['inputs']={str(x.relative_to(P)).replace('\\','/'):sha(x)for x in sorted((P/'models').rglob('*'))if x.is_file()and(not demo or x.stem in ids)}
 if not demo:
  call(P,'src/claims.py',D,mode)
  claims=rows(D/'claims.csv')
  diff.extend([v['claim_id'],v['expected'],v['actual']]for v in claims if v['status']=='MISMATCH')
  if diff:raise ValueError('claim mismatch')
  log['claims']={k:sum(a['status']==k for a in claims)for k in sorted({z['status']for z in claims})}
 log.update(model_count=len(ids),scope=status,checked_artifacts=len(checked))
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('command',choices=('verify','example','reproduce'))
 parser.add_argument('--out',required=True,type=Path)
 parser.add_argument('--case',choices=['control'])
 args=parser.parse_args();mode=args.command;demo=mode=='example'
 if demo!=(args.case=='control'):parser.error('use --case control only for example')
 D=args.out.resolve()
 if D.is_relative_to(P)and D.relative_to(P).parts[:1]in [(k,)for k in ('src','data','expected','figures','tables','models','docs','checks','environment')]:parser.error('use a separate output directory')
 D.mkdir(parents=True,exist_ok=False)
 checked=[];diff=[]
 log=dict(start=now(),command=sys.argv,python=sys.version,platform=platform.platform(),version=sha(P/'run.py'),steps=[],keys='G state x, K trial/design with X or J, J session/snapshot, R design and view. Nested control records use complete event assignments.')
 try:
  main()
  log.update(status='PASS',exit=0)
 except BaseException as ex:
  if not diff:diff.append(['exception','successful check',repr(ex)])
  log.update(status='MISMATCH',exit=1);raise
 finally:
  log.update(end=now(),differences=len(diff),first=diff[:1])
  save(D/'run.json',log);sheet(D/'differences.csv','key expected actual',diff);sheet(D/'checked.csv','file comparison sha256',checked)
  print(mode,log['status'],len(diff),'difference(s)')
