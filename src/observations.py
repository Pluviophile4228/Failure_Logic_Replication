"""Derive reporting slices from keyed G states, the five-model R check and the J ledger."""
import sys,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from records import *
G,J,C,R,out=map(Path,sys.argv[1:])
out.mkdir(parents=True)
b8=[];G9=read(G/'q9_full_MF1/model.json')
for name in ['q9_full_TL','q9_full_MF1']:
 a=read(G/name/'model.json');z=list(states(G/name/'states.jsonl.gz'))
 v=Counter(t['status']for t in sheet(G/name/'candidates.csv.gz'))
 b8.append([name,len(z),sum(t['Q']for t in z),len(a['Q']),sum(v.values())-v['INFEASIBLE'],v['SUFFICIENT'],v['INSUFFICIENT'],v['UNRESOLVED'],v['INFEASIBLE']])
emit(out/'table08.csv','model records target relations feasible sufficient insufficient unresolved infeasible',b8)
reference=read(C/'reference.json')
lookup={ident(v['x']):v for v in reference['a6de72a363ff']}
orig={ident(json.loads(v['state'])):v for v in sheet(P/'tables/table09_rows.csv')}
joint=[];counts=defaultdict(Counter)
for a in states(G/'q9_full_MF1/states.jsonl.gz'):
 x=a['x'];k=ident(x);z=lookup.pop(k);o=z['obs'];h=orig.pop(k)
 assert o==json.loads(h['readouts'])and z['ports']==json.loads(h['ports'])
 hits=[q['id'] for q in G9['Q'] if all(x[n] in vs for n,vs in q['when'].items())]
 assert sorted(hits)==sorted(i for i,b in json.loads(h['historical_hits']).items() if i!='union'and b)
 assert bool(hits)==bool(a['Q'])==bool(o['phi'])
 if not hits:continue
 for b in hits+['union']:counts[b].update({v:o[v] for v in ('A','C','T','phi')})
 joint.append([compact(x),'|'.join(hits),len(hits)>1,o['A'],o['C'],o['T'],o['chi'],compact(a['ports'])])
assert not lookup and not orig
emit(out/'figure10.csv','state matching_branches overlap A C T U0 ports',joint)
emit(out/'cross.csv','branch A C T support',[[n,c['A'],c['C'],c['T'],c['phi']]for n,c in sorted(counts.items())])
q10=[];spec=[];snaps=[];views=[['phi'],['phi','chi'],['phi','p']]
for u,label in [('16e922fdc450','TL'),('71448de55dce','MF1')]:
 rows=defaultdict(list)
 for z in reference[u]:rows[ident(z['x'])].append(z)
 model=read(J/'models'/(u+'.json'));q=next(s for s in states(J/'traces'/(u+'.answers')) if s['mode']=='full'and all(t['value']==0 for t in s['steps']))
 for stage,sid in enumerate([q['start']]+[t['post']for t in q['steps']]):
  s=model['snapshots'][sid]
  z=[{a['obs']['phi']for a in group if a['d'].items()>=s['known'].items()} for group in rows.values()]
  snaps.append([u,q['id'],stage,sid,compact(s['known']),len(s['branches']['phi']),z.count({1}),z.count({0}),z.count({0,1})])
 for names in views:
  ext=need=0;keys=set();partial=defaultdict(int)
  for k,rs in rows.items():
   def vals(rr):return sorted({tuple(a[t]for t in names)for a in rr})
   v=vals([a['obs']for a in rs]);h0=vals(rs[0]['H'].values())
   ext+=len(h0)>1;need+=len(v)>1;local=[]
   for field in rs[0]['d']:
    for bit in (0,1):
     possible=vals([z['obs'] for z in rs if z['d'][field]==bit])
     partial[field,bit]+=len(possible)>1
    if any(all(a['d'][j]==b['d'][j]for j in a['d'] if j!=field)and vals([a['obs']])!=vals([b['obs']]) for a,b in itertools.combinations(rs,2)):local.append(field)
   assert bool(local)==(len(v)>1)
   keys.update(local);spec.append([label,compact(dict(k)),'+'.join(names),compact(h0),compact(v),compact(sorted(local)),int(len(v)>1 and len({t[0]for t in v})==1)])
  assert len(set(partial.values()))==1
  q10.append([label,'+'.join(names),ext,need,next(iter(partial.values())),0,compact(sorted(keys))])
emit(out/'figure11.csv','goal state scope free_interface joint depends consequence_fixed_detail_open',spec)
emit(out/'table10.csv','goal scope downstream both_unknown either_one_known both_known fields',q10)
emit(out/'updates.csv','model session step snapshot answers branches certain_true certain_false unresolved',snaps)
pilot=[]
for row in states(J/'pilot/traces/71448de55dce.answers'):
 if row['chain']in ('bb2896e1b9d2','35d478f284ba','12045d1ccfb9'):
  pilot.append([row['id'],compact(row['names']),compact([[s['key'],s['value']]for s in row['steps']]),row['start'],row['end'],row['stop'],compact(row['result'])])
emit(out/'x20.csv','session view requests before after reason output',pilot)
totals=read(R/'totals.json')
emit(out/'table11.csv','input trial states first second third',[[f,t,n,*v]for f,t,n,v in totals['models']if n!=108])
emit(out/'five_models.csv','input trial states first second third',[[f,t,n,*v]for f,t,n,v in totals['models']])
d=[indexed(states(G/n/'states.jsonl.gz'))for n in ('x_first','x_auto')]
plot=[]
for a,b in itertools.permutations(('OL','IL','CD','IR','OR'),2):
 key=ident(dict(at1=a,at2=b,request='none',engine='available'))
 x,y=[t[key]['ports']for t in d]
 plot.append([a,b,x['revert1'],x['IL.format1'],x['IR.format1'],x['EWD.auto1'],y['revert2'],y['IL.format2'],y['IR.format2'],y['EWD.auto2'],int(y['EWD.auto2']=='0')])
emit(out/'figure16.csv','first second routing1 IL1 IR1 visible1 routing2 IL2 IR2 visible2 lost',plot)
print(compact(dict(states=len(plot),loss=sum(i[-1]for i in plot),x20=len(pilot),joint_rows=len(joint),scopes=[a[3]for a in q10])))
