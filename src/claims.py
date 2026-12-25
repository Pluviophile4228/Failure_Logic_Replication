"""Measure manuscript claims from the products of this run, after all comparisons."""
import csv,sys,json
from pathlib import Path
P=Path(__file__).resolve().parents[1]
D=Path(sys.argv[1]);mode=sys.argv[2];archive=mode=='index'
def use(local,prior):return P/prior if archive else D/local
def data(p):return json.loads(p.read_bytes())
def rows(p):
 with p.open(encoding='utf-8-sig',newline='')as f:return list(csv.DictReader(f))
def ints(v,fields):return [int(v[k])for k in fields.split()]
def values(v):return '/'.join(str(n)for n in v)
def withkey(rr,k,z):return next(x for x in rr if x[k]==z)
def tab(n,area='slices'):return rows(use(area+'/'+n+'.csv','tables/'+n+'.csv'))
def hydro(n):return tab(n,'hydro')
def knowledge(n):return tab(n,'K')
def result():
 got={}
 for x in tab('per_model','records'):
  got['G.'+x['model_id']]=ints(x,'records established opposite unresolved relations')
 for x in tab('table13','records'):
  got['total.'+x['system'].split()[0]]=ints(x,'models records established opposite unresolved relations')
 m=data(use('records/metrics.json','expected/metrics.json'))
 got['total.determinate']=[m['established']+m['opposite'],m['established'],m['unresolved']]
 got['delete']=ints(m,'deletions relaxations counter open_only')
 got['ports']=ints(m,'ports stage_flags')
 for v in hydro('table05'):got['H.'+v['case']]=ints(v,'normal alternate emergency unique_inlets')+[v['combinations']]
 paths=rows(use('hydro/fig07_paths.csv','figures/hydro/fig07_paths.csv'))
 got['H.routes']=[len(paths),len({(v['wheel'],v['inlet'])for v in paths})]
 got['H.scope']=list(int(v['route_count'])for v in hydro('table06'))
 tree=rows(use('hydro/tree_W.csv','data/hydro/tree_W.csv'))
 mini=rows(use('hydro/minimal_sets.csv','data/hydro/minimal_sets.csv'))
 got['H.tree']=[len(tree),sum(int(t['tree_Z'])for t in tree),sum(t['scope']=='W'and t['order']=='3'for t in mini),sum(int(t['different'])for t in tree)]
 eight=rows(use('hydro/fig08_states.csv','figures/hydro/fig08_states.csv'))
 got['H.process']=[sum(int(t[f])for t in eight)for f in ['R','chi']]
 for v in hydro('table07'):got['H.'+v['policy']]=ints(v,'feasible_candidates sufficient_candidates minimal_sets')
 group=lambda s:{v['bits']for v in mini if v['scope']==s}
 got['H.delta']=[len(group('D')&group('I')),len(rows(use('hydro/added_D.csv','data/hydro/added_D.csv'))),sum(int(v['feasible_candidates'])-int(v['sufficient_candidates'])for v in hydro('table07'))]
 for v in tab('table08'):got['brake.'+v['model']]=ints(v,'records target relations feasible sufficient')
 for v in tab('cross'):got['intersect.'+v['branch']]=ints(v,'A C T support')
 for v in tab('table10'):got[v['goal']+'.'+v['scope']]=ints(v,'downstream both_unknown either_one_known both_known')
 for u,m in [('16e922fdc450','certain_true'),('71448de55dce','branches')]:
  got['update.'+u]=[int(x[m])for x in tab('updates')if x['model']==u]
 for v in tab('x20'):
  if v['session'].endswith('.1'):got['X20.'+v['session'].split('.')[0]]=json.loads(v['output'])['joint']
 got['A2']=[int(v['number'])for v in knowledge('dual_A2')]
 got['X10']=[int(v['command_available']) for v in knowledge('dual_X10')if v['design']in ('0','2')]
 tri=knowledge('dual_A3')
 for label,group3 in [('X',[v for v in tri if v['kind']=='X']),('both',tri)]:
  n=sum(int(v['direct'])for v in group3);got['A3.'+label]=[len(group3),n,len(group3)-n]
 got['A3.queries']=[sum(int(t[k])for t in knowledge('dual_queries'))for k in ['batch','all']]
 for trial in ('2e90a6ef7a','167596f063'):
  combo=[v for v in rows(use('K/brake_combinations.csv','data/K/brake_combinations.csv'))if v['trial']==trial and v['judgement_00']!='IMPOSSIBLE']
  got['K.'+trial]=[len(combo),sum(len({v['judgement_'+q]for q in ('00','01','10','11')})==1 for v in combo),sum(v['judgement_00']=='YES'for v in combo)]
 cuts=next(v for v in knowledge('table11_cuts') if v['trial']=='31257e5f22')
 got['gear.cuts']=[len(json.loads(cuts['minimal_sets']))]
 for v in tab('five_models'):got['R.'+v['input']]=ints(v,'states first second third')
 got['R.main']=ints(data(use('R/totals.json','data/R/totals.json')),'states pairs vectors comparisons')
 j=data(use('joint_check/check_summary.json','expected/J/check_summary.json'))['counters']
 got['J.main']=ints(j,'primary_pairs primary_vectors primary_initial restored_states receipt refusal')
 for v in tab('table12','control'):got['N.'+v['id']]=ints(v,'hit miss unresolved candidate_unresolved relations sufficient minimal_sets')
 c=data(use('control/control_summary.json','data/control/control_summary.json'))
 for target,v in c['wiring_changes'].items():got['wire.'+target]=ints(v,'outcome process_only joint outcome_01 outcome_10 process_only_01 process_only_10')
 got['wire.sets']=ints(c['FC2_cutsets'],'original rewired common removed added')
 got['N.ext']=[c['open_FC1_add_P4']]
 got['N.gates']=[c['original_alias']['FC2']['N21_N22_pairs']]
 for goal,v in c['original_alias'].items():got['N.orders.'+goal]=ints(v['exact_orders'],'2 3')+[v['visible_members']]
 got['N.keys']=ints(c,'state_keys_checked candidate_keys_checked')
 b=rows(use('slices/figure16.csv','figures/figure16.csv'))
 got['X.ordered']=[len(b),sum(int(v['lost'])for v in b)]
 got['X.swap']=[next(int(v['lost'])for v in b if v['first']==x and v['second']==y)for x,y in [('OL','CD'),('CD','OL')]]
 boundaries=data(D/'J/traces/boundaries.json' if mode=='reproduce'else P/'data/J/traces/boundaries.json')
 got['J.multi']=[len(boundaries),int(next(v for v in boundaries if v['test']=='same_multivalued')['lookup'])]
 fg=rows(use('slices/figure10.csv','figures/figure10.csv'))
 got['process.A']=[sum(int(t[k])for t in fg)for k in ['A','U0']]
 for t in ['E2 P4','E2 F1 P4']:
  pairs={tuple(int(x[k])for k in ('FC2_old','FC2_new','process_old','process_new'))for x in rows(use('control/port_examples.csv','figures/control/port_examples.csv'))if x['events']==t}
  assert len(pairs)==1
  got['witness.'+t.replace(' ','_')]=list(pairs.pop())
 got['X.fields']=[sum(t['model_id']==z for t in rows(use('records/stage_supplement.csv','data/stage_supplement.csv')))for z in ['x_manual','x_parameter']]
 got['totals.false']=[sum(int(x[k])for x in tab('per_model','records'))for k in ('false_positive','missed','final_flags')]
 return {k:values(a)for k,a in got.items()}
found=result()
if archive:
 (D/'measurements.json').write_text(json.dumps(found,indent=2),encoding='utf8')
else:
 claim=rows(P/'coverage.csv')
 assert len(claim)==len({c['claim_id']for c in claim})
 for x in claim:
  for tag in ('input','code_entry','evidence_file'):
   for v in x[tag].split(';'):
    if v!='-' and not (P/v).exists():raise FileNotFoundError(v)
  if x['claim_id']in found:
   val=found.pop(x['claim_id'])
   x['actual']=val
   x['status']=('REPRODUCED'if mode=='reproduce'else 'ARCHIVE_ONLY') if val==x['expected'] else 'MISMATCH'
  else:assert x['status']in ['SOURCE_CHECKED','ARCHIVE_ONLY','BLOCKED']
 assert not found
 with (D/'claims.csv').open('x',encoding='utf8',newline='')as f:
  out=csv.DictWriter(f,fieldnames=list(claim[0]));out.writeheader();out.writerows(claim)
