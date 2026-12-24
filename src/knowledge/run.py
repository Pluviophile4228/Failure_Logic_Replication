"""Replay K at the published local-model boundary or only recount its records."""
from pathlib import Path
import json,sys,csv,hashlib,shutil,platform,subprocess,datetime as dt
from collections import Counter

SRC=Path(__file__).resolve().parent
BASE=SRC.parents[1]
INP=BASE/'models/K'
OLD=BASE/'data/K'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pack(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def put(f,v):
 with f.open('x',encoding='utf8')as out:json.dump(v,out,indent=1,ensure_ascii=False)
def load(file):
 with file.open(encoding='utf8',newline='')as f:return list(csv.DictReader(f))
def emit(file,cols,rows):
 with file.open('x',encoding='utf8',newline='')as f:
  c=csv.writer(f,lineterminator='\n');c.writerow(cols.split())
  for row in rows:c.writerow([pack(v) if isinstance(v,(list,dict))else v for v in row])
def time():return dt.datetime.now().astimezone().isoformat()
def execute(out,log):
 # Match the historical working layout. No archived output is staged.
 stage=out/'stage';shutil.copytree(INP,stage)
 for f in ['driver.py','core/solve.py','prior/core/build.py']:
  (stage/f).parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(SRC/f,stage/f)
 args=[sys.executable,'-I','-B','-S','-X','utf8','driver.py',str(out/'runs'),'series.json']
 handle=subprocess.run(args,cwd=stage,capture_output=True,encoding='utf8',errors='replace')
 log['driver']={'command':args,'exit':handle.returncode,'stdout':handle.stdout,'stderr':handle.stderr}
 handle.check_returncode()
 for d in (out/'runs').iterdir():
  if d.is_dir():
   for name,token in read(d/'frozen.json').items():assert sha(d/name)==token
 log['seal_time']=time()

def compare(out,observed,diffs):
 # Structured comparisons tolerate object key order, preserving arrays.
 results=[]
 for name,token in read(OLD/'index.json').items():
  a=OLD/name;b=observed/name
  assert sha(a)==token,name
  actual=sha(b)if b.is_file()else ''
  result='byte'if token==actual else 'different'
  if result=='different'and b.is_file()and name.endswith('.json'):
   if read(a)==read(b):result='content'
   elif b.name=='seal.json':
    z=read(a);v=read(b)
    if z['condition']==v['condition']and all(read(q)['model']==sha(q.with_name('model.json'))for q in (a,b)):result='derived'
  if result=='different':diffs.append((name,token,actual))
  results.append((name,token,actual,result))
 emit(out/'files.csv','key recorded observed match',results)
 return dict(Counter(q[-1]for q in results))

def key(s):return (s['kind'],tuple(sorted(s['events'])),tuple(sorted(s['ext'].items())))
def cuts(rows,ext):
 sets=[frozenset(s['events'])for s in rows if s['ext']==ext and s['kind']=='J'and s['value']=='YES']
 return sorted('+'.join(sorted(t)) for t in sets if not any(u<t for u in sets))
def branch_hits(m,x):
 return [q['id']for q in m['Q']if all(x[k]in values for k,values in q['when'].items())]
def summarize(base,out,series):
 trialstats=[];aa=[];comparisons=[];a3=[];a3_queries=[];b4=[];valves=[];gear=[];gearCuts=[];illustration=[];power=[]
 archived=read(OLD/'ref.json')
 joined={(s['trial'],int(s['x_id'])):s for s in load(OLD/'a2_reference.csv')}
 hist_terms={(s['trial'],s['term']):s for s in load(OLD/'a2_references_terms.csv')}
 counters={(s['trial'],int(s['j_id'])):s for s in load(OLD/'brake_counterexamples.csv')}
 for trial,t in series.items():
  group=t['group'];d=base/'runs'/trial;panel=read(d/'before.json');n=panel['length']
  source=read(INP/t['public'])
  assert read(d/'access.json')['input']==sha(INP/t['public'])
  public_id=Path(t['public']).stem
  models=panel['designs']
  assert len(models)==len({pack(v)for v in models})==len(archived[trial])
  reset=read(d/'reset.json')['items'];all_ids=read(d/'all.json')['models']
  tape=[json.loads(line)for line in (d/'exchange.jsonl').read_bytes().splitlines()]
  count=Counter(v['question']['mode']for v in tape)
  grid=[];cells=[];proofs=[]
  for j,design in enumerate(models):
   sub=d/str(j);states=read(sub/'states.json');graph=read(sub/'model.json')
   assert read(sub/'seal.json')['condition']==design
   assert read(sub/'seal.json')['model']==sha(sub/'model.json')
   assert len({key(s)for s in states})==len(states)
   assert [s['value']for s in states]==archived[trial][j],(trial,j)
   assert all((s['kind']=='X')==(i<n)for i,s in enumerate(states))
   assert all(bool(branch_hits(graph,s['x']))==(s['value']=='YES')for s in states[:n])
   if grid:assert [key(s)for s in states]==[key(s)for s in grid[0]]
   grid.append(states);cells.append(read(sub/'rules.json')['audit']);proofs.append(graph)
  trialstats.append([trial,public_id,group,len(models),n,len(grid[0])-n,count['reset'],count['batch'],count['all'],all_ids])
  if group=='A2':
   j,=all_ids;rows=grid[j];g=proofs[j]
   picks=cuts(rows,{})
   for q in g['Q']:
    a=hist_terms[trial,q['id']]
    assert q['when']==json.loads(a['guard'])and q['states']==int(a['support'])and int(a['counterexamples'])==0
   aa.append((trial,j,models[j],len(picks),picks))
   for i,z in enumerate(rows[:n]):
    a=joined[trial,i];rule=cells[j]['C1'];record=z['traces'][0][1]['C1']
    assert json.loads(a['x'])==z['x']and json.loads(a['facts'])==models[j]
    assert int(a['design'])==j and a['C1_inputs']==record[1]and json.loads(a['C1_rows'])==record[3]
    assert a['C1_output']==z['ports']['C1']and a['loss_of_command']==z['value']
    assert json.loads(a['C1_rejections'])==rule['test']and [a['C1_selected']]==rule['used']
    assert json.loads(a['covering_terms'])==branch_hits(g,z['x'])
    if i==10:comparisons.append((trial,j,models[j],z['x'],record[1],rule['used'],rule['test']['monitor'],rule['test']['alternate'],z['ports']['C1'],z['ports']['C2'],int(z['ports']['OUT']=='0'),z['value'],branch_hits(g,z['x'])))
  if group=='A3':
   j,=all_ids
   for i,z in enumerate(grid[j]):
    a=reset[i];questions=[u['key']for u in a['steps']]
    assert a['value']==z['value'] and j in a['end']
    assert bool(questions)==(len({states[i]['value']for states in grid})>1)
    a3.append((trial,j,models[j],i,z['kind'],z['events'],int(not questions),questions,a['value']))
   a3_queries.append((trial,j,models[j],count['batch'],count['all']))
  if group=='BGap':
   for i,z in enumerate(grid[0][n:],n):
    judgement=[rows[i]['value']for rows in grid];xid=None;actual_counters=[]
    expected=[u for u,s in enumerate(grid[0][:n])if set(z['events'])<=set(s['events'])]
    for rows in grid:
     rec=rows[i];assert rec['extensions']==expected
     example=next((u for u in expected if rows[u]['value']=='NO'),None)
     assert rec['value']==('IMPOSSIBLE'if not expected else 'NO'if example is not None else 'YES')
     assert example==rec['counter'];actual_counters.append(example)
    assert len(set(judgement))==1
    if judgement[0]=='NO':
     witness=counters[trial,i]
     xid=next(u for u in expected if all(rows[u]['value']=='NO' for rows in grid))
     assert int(witness['common_X'])==xid and witness['events']=='+'.join(z['events'])
     assert witness['common_X_events']=='+'.join(grid[0][xid]['events'])
    b4.append((trial,t['goal'],i,z['events'],len(expected),*judgement,actual_counters,xid))
  if group.startswith('C'):
   for j,facts in enumerate(models):
    for part in ['general','extend']:
     rule=cells[j][part]
     for name,why in rule['test'].items():
      ruledef=next(v for v in source['rules']if v['id']==name)
      valves.append((trial,public_id,group,j,part,rule['type'],rule['pins'],name,ruledef['types'],ruledef['pins'],ruledef['when'],why,int(name in rule['used']),rule['mode']))
    if group in ('C4','C3'):
     ext=dict(hyd='1',extendDrive='1',generalDrive='1')
     ev=cuts(grid[j],ext)
     gearCuts.append((trial,group,n,j,facts,ext,ev))
   if group=='C4':
    (cell,)=panel['catalog']
    assert set(panel['catalog'][cell]['users'])=={'general','extend'}
    for i,s in enumerate(grid[0][:n]):
     p=[rows[i]['ports'] for rows in grid]
     vector=[(int(v['OUT']),int(v['OUT']=='1' and v['general']=='1' and s['x']['extend']=='zero'),int(v['general']))for v in p]
     obs=[int(len({(y[0],y[j])for y in vector})>1)for j in range(3)]
     assert obs[0]==bool(reset[i]['steps'])
     gear.append((trial,public_id,n,i,s['x'],cell,models,p,vector,*obs))
     if not obs[0]and obs[1]:
      for j,a in enumerate(p):
       illustration.append((trial,n,i,j,models[j],s['x'],a['hyd'],a['generalDrive'],a['general'],a['extendDrive'],a['extend'],a['front'],a['left'],a['right'],*vector[j][:2]))
 root,=([a for a in aa if not any(a[2].values())])
 emit(out/'dual_A2.csv','trial design permissions number cutsets removed_vs_monitor',[(*a,sorted(set(root[-1])-set(a[-1])))for a in aa])
 emit(out/'dual_X10.csv','trial design permissions state first_inputs chosen rejected_monitor rejected_alternate C1 C2 command_available loss_of_command coverage',comparisons)
 emit(out/'dual_A3.csv','trial design facts index kind events direct queried final',a3)
 emit(out/'dual_queries.csv','trial design facts batch all',a3_queries)
 emit(out/'brake_combinations.csv','trial goal j_id events extension_count judgement_00 judgement_01 judgement_10 judgement_11 counter_by_design common_counter',b4)
 emit(out/'table11_applicability.csv','trial input group design component type actual_pins rule types allowed_pins conditions rejected_by selected node_status',valves)
 emit(out/'table11_cuts.csv','trial group states design facts fixed_external minimal_sets',gearCuts)
 emit(out/'table11_gear.csv','trial input states x_id x field designs ports_by_design phi_chi_b_by_design need_phi need_phi_chi need_phi_b',gear)
 emit(out/'paths.csv','trial states x_id design facts x pressure general_drive general_output extend_drive extend_output front left right phi chi',illustration)
 emit(out/'trials.csv','trial input group designs X_per_design J_per_design reset_requests batch_requests all_requests retained_after_all',trialstats)
 return dict(trials=len(trialstats),designs_across_trials=sum(t[3]for t in trialstats),
             A2_cutsets={str(a[1]):a[3]for a in aa},
             A3_direct={t:sum(q[6]for q in a3 if q[4]==t)for t in ['X','J']},
             A3_after={t:sum(1-q[6]for q in a3 if q[4]==t)for t in ['X','J']},
             A3_queries={'batch':sum(q[-2]for q in a3_queries),'all':sum(q[-1]for q in a3_queries)},
             BGap_combinations={trial:dict(Counter(b[5]for b in b4 if b[0]==trial))for trial in sorted({b[0]for b in b4})},
             gear={str(n):[sum(z[-3+j]for z in gear if z[2]==n)for j in range(3)]for n in sorted({z[2]for z in gear})})

def main():
 if len(sys.argv)!=3 or sys.argv[1]not in ('verify','reproduce'):raise SystemExit('knowledge/run.py verify|reproduce OUT_DIR')
 mode=sys.argv[1];out=Path(sys.argv[2]).resolve();out.mkdir(parents=True)
 log=dict(mode=mode,start=time(),python=sys.version,platform=platform.platform(),scope='selected K trials',entry=sha(Path(__file__)))
 diffs=[]
 try:
  selection=read(INP/'series.json')
  if mode=='reproduce':execute(out,log)
  source=out if mode=='reproduce' else OLD
  log['comparison_time']=time();log['file_matches']=compare(out,source,diffs)
  if diffs:raise ValueError('file mismatch')
  log['key']='trial, design condition, exact X or J with external settings'
  log['recalculated']=summarize(source,out,selection)
  for name in ('dual_A2','dual_X10','dual_A3','dual_queries','table11_gear','table11_cuts','table11_applicability','paths','brake_combinations','trials'):
   base=BASE/'figures/gear'if name=='paths'else OLD if name in ('brake_combinations','trials')else BASE/'tables'
   expected=base/(name+'.csv');new=out/expected.name
   if load(expected)!=load(new):diffs.append((name,sha(expected),sha(new)))
  if diffs:raise ValueError('report mismatch')
  log.update(status='REPRODUCED'if mode=='reproduce'else 'ARCHIVE_ONLY',exit=0)
  print(pack(log['recalculated']))
 except BaseException as error:
  if not diffs:diffs.append(('exception','',repr(error)))
  log.update(status='MISMATCH',exit=1);raise
 finally:
  log.update(finish=time(),differences=len(diffs),first=diffs[:1])
  emit(out/'differences.csv','key reference actual',diffs);put(out/'run.json',log)
if __name__=='__main__':main()
