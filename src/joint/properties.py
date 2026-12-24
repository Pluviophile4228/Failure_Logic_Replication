"""Boundary exercises for the same relation-level projection used during questioning.
No engineering model is passed to these examples."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from logic import DD,restrict,joint,reltest,variation,sample,Engine
def get(p):return json.loads(Path(p).read_bytes())
def dump(p,data):
 with p.open('x',encoding='utf8',newline='\n')as f:json.dump(data,f,ensure_ascii=False,indent=1)
def toy():
 D=DD({'a':[0,1],'b':[0,1],'interface':[0,1]})
 a=D.atom('a',1);b=D.atom('b',1);n=D.neg(a);z=D.op('^',a,b);eq=D.neg(z);f=D.atom('interface',1)
 cells=[]
 def probe(label,K,J,truth,local=None):
  res=reltest(D,K,J,['a','b'])
  actual=[];projections=[]
  for x in [0,1]:
   for y in [0,1]:
    d={'a':x,'b':y}
    if D.fix(K,d):
     Y=sorted(k for k,v in J.items()if D.fix(v,d))
     actual.append(Y)
     projections.append(dict(design=d,Y=Y,marginal=[sorted(set(t))for t in zip(*Y)]))
  assert actual==truth
  change=len({tuple(x)for x in truth})>1
  assert res['differ']==int(change)
  assert res['feasibility_change']==int(len({bool(x)for x in truth})>1)
  assert res['compatible']==int(bool(truth))
  pair=None
  if change:
   pair=next([u,v]for u in projections for v in projections if u['Y']!=v['Y'])
  cells.append(dict(test=label,allowed=projections,lookup=bool(res['differ']),outcome_union=sorted(k for k,v in res['joint'].items()if v),any_response=bool(res['feasible']),feasibility_change=bool(res['feasibility_change']),guarantees_one=bool(truth)and all(x==['1']for x in truth),pair=pair,local=local))
 probe('same_multivalued',eq,{'0':1,'1':1},[['0','1'],['0','1']],variation(D,[f],['interface']))
 probe('same_marginals',eq,{'00':n,'11':n,'01':a,'10':a},[['00','11'],['01','10']])
 probe('one_empty',eq,{'1':a},[[],['1']])
 probe('both_empty',eq,{'1':0},[[],[]])
 probe('coupled_xor',eq,joint(D,[z]),[['0'],['0']])
 probe('coupled_a',eq,joint(D,[a]),[['0'],['1']])
 probe('masked_after_substitution',eq,joint(D,[D.at(f,'interface',0)]),[['0'],['0']],variation(D,[f],['interface']))
 probe('no_design',0,joint(D,[a]),[])
 assert cells[1]['allowed'][0]['marginal']==cells[1]['allowed'][1]['marginal']
 assert not cells[3]['guarantees_one'] and cells[6]['local']==1
 return cells
def widen(public,req):
 e=Engine(public,req);D=e.D;table=[]
 for name in req.get('partition',[]):
  for term in e.branches[name]:
   box=term['when'];start=e.box(box)
   for axis,vs in box.items():
    rest=e.box({k:v for k,v in box.items()if k!=axis})
    for target in ('phi',name):
     atom=e.outputs[target];assert start and not D.mul(start,D.neg(atom))
     bad=D.mul(rest,D.neg(start),D.neg(atom))
     result=dict(process=name,term=term['id'],axis=axis,when=box,test=target,feasible=e.g.count(start),
        drop_all=dict(counter_count=e.g.count(bad),opposite=e.trace(sample(D,bad))),variants=[])
     for v in D.d[axis]:
      if v in vs:continue
      added=D.mul(rest,D.atom(axis,v));no=D.mul(added,D.neg(atom))
      result['variants'].append(dict(add=v,new=e.g.count(added),counter_count=e.g.count(no),allowed=not no,
              added_witness=e.trace(sample(D,added)),opposite=e.trace(sample(D,no))))
     table.append(result)
 return table
if __name__=='__main__':
 dest=Path(sys.argv[1]);dump(dest/'traces/relax.json',widen(get('public/a6de72a363ff.json'),get('requests/u.json')))
 dump(dest/'traces/boundaries.json',toy())
