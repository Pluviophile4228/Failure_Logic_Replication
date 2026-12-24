from fractions import Fraction as Q
from semantics import Project,build_cuts
from respond import trials,seed_state,close

def minimal(pool):
 return sorted(a for a in pool if not any(b!=a and a&b==b for b in pool))

def downward(n,items):
 # Collect an exact extension witness per projected positive term.
 hit={a:a for a in sorted(items)}
 for i in range(n):
  for a in list(hit):
   hit.setdefault(a&~(1<<i),hit[a])
 return hit

def positive(n,Y,N,C):
 B=lambda i:format(i,'0%db'%n)
 space=set(range(1<<n)); feasible=downward(n,Y|N);bad=downward(n,N)
 sure=set(feasible)-bad.keys()
 cut=set(feasible)-downward(n,(Y|N)-C).keys()
 m=minimal(sure)
 sets=dict(Y=Y,N=N,Q=feasible,F=sure,M=m,cut=cut,struct_min=minimal(cut))
 props={B(i):dict(possible=B(feasible[i]) if i in feasible else None,
      non_target=B(bad[i]) if i in bad else None,system=i in sure,structural=i in cut,minimal=i in m)for i in sorted(space)}
 deletion={B(i):{B(j):B(bad[j])for j in sorted(space) if i&j==j and j!=i}for i in m}
 return dict(sets={k:list(map(B,sorted(v)))for k,v in sets.items()},terms=props,proper=deletion)

def run(tag,c,m,d,t,policy):
 a=c['assumption'].get(tag);side=a['side'] if a else d['assumption']['sides'][0];u=None
 if a:
  l,u=next(x['interval']for x in d['assumption']['conditions'] if x['id']==a['cell'])
  assert l==u
 proj=Project(m,t,side,d['assumption']['select'],dict(u=u))
 n=len(m['order']);Y=set();N=set();C=set();exact={}
 for x in range(1<<n):
  v=proj.describe(x);live=v['U']
  if not live:C.add(x)
  zero=proj.realize(v,Q(0))
  witness=None
  if policy=='static':
   options={}
   if live:witness=proj.realize(v,(1+t)/2)
  else:
   # W is a restriction of P5, never a reverse positive-flow guarantee.
   default=seed_state(c,m,v)
   observed,why=close(c,default,policy)
   zero=dict(given=sorted(default),derived=why,policy=policy,position='initial',request=False,active=[],
       history='no release; no positive prior stock required',delivered=[],force=[],rho='0',
       key=c['scope']['demand'],assume='no positive supply response by W; sensing and actuation not forced by fault alone')
   options=trials(c,m,v,policy if policy!='window' else c['window_policy'],tag==c['guard'])
   success=[o for o in options.values()if isinstance(o,dict)]
   top=Q(v['bound']) if v['bound'] is not None else Q(1)
   if success and top>t:
    witness=dict(profile=success[0],rho=str((top+t)/2),reference='1',others='all other banks dry and wheels inactive')
  Y.add(x)
  if witness is not None:N.add(x)
  exact[v['bits']]=dict(**v,block={p['id']:sorted(set(p['events'])&set(v['effective']))for p in m['paths'] if p['id']not in live},
                           target=zero,profiles=options,non_target=witness)
 ans=positive(n,Y,N,C)
 cuts,steps=build_cuts(m)
 assert sorted(int(j,2) for j in ans['sets']['struct_min'])==cuts
 return dict(order=m['order'],threshold=str(t),assumption=a,policy=policy,key=c['scope'],exact=exact,
             cuts=steps,**ans)

def joint(bundle):
 worlds=[bundle[x]for x in ['I','D']]
 n=len(worlds[0]['order'])
 def ints(k):return [{int(b,2)for b in a['sets'][k]}for a in worlds]
 def union(k):return set.union(*ints(k))
 out=positive(n,union('Y'),union('N'),set.intersection(*ints('cut')))
 out['both_M']=sorted(set.intersection(*(set(a['sets']['M'])for a in worlds)))
 out['both_F']=sorted(set.intersection(*(set(a['sets']['F'])for a in worlds)))
 assert out['sets']['F']==out['both_F']
 out['withdrawn']={k:dict(values=[a['terms'][k]['system']for a in worlds],
    status='CONDITIONAL_TL' if v['system'] else 'DEPENDS' if any(a['terms'][k]['system']for a in worlds)else 'NOT_ENSURED')
    for k,v in out['terms'].items()}
 return out

def back(a):
 n=len(a['order'])-1;results={}
 for label,fixed in [('zero',True),('free',False)]:
  Y=set();N=set();uncut=set()
  for bits,row in a['exact'].items():
   if fixed and bits[-1]=='1':continue
   x=int(bits[:-1],2)
   if row['target']:Y.add(x)
   if row['non_target']:N.add(x)
   if row['U']:uncut.add(x)
  results[label]=positive(n,Y,N,(Y|N)-uncut)['sets']
 return results
