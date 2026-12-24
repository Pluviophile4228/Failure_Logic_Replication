"""Compile a port DAG into logic using masks over the Cartesian product of state axes."""
import itertools,hashlib,sys,json,random,copy
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
def put(f,d):
 with f.open('xb')as z:z.write(json.dumps(d,ensure_ascii=False,separators=(',',':')).encode())
def first(m):return (m&-m).bit_length()-1
def compile_ports(d):
 axes=d['axes'];names=list(axes);dim=[a['values'] for a in axes.values()]
 assert all(v and len(set(v))==len(v)and '*'not in v for v in dim)
 U=list(itertools.product(*dim));full=(1<<len(U))-1
 lit={k:{v:0 for v in dom}for k,dom in zip(names,dim)}
 for j,t in enumerate(U):
  for k,v in zip(names,t):lit[k][v]|=1<<j
 root,hit=d['target'];order=[];ports={};masks={};gaps={};fan={};wires={}
 def visit(k,stack):
  if k in stack:raise ValueError(('unresolved feedback',stack,k))
  if k in ports:return
  b=d['nodes'][k];t=b['type'];ty=d['types'][t];own=b.get('axis')
  assert set(b['in'])==set(ty['inputs']) and (own is None or own in lit)
  inp=[];src=[]
  for name in ty['inputs']:
   wire,s=b['in'][name];visit(s,stack+[k])
   wires.setdefault(wire,[])
   wires[wire].append([s,k,name])
   src.append(s);inp.append([wire,s,name]);fan.setdefault(s,[]).append(k)
  vals=list(dict.fromkeys(ty.get('domain',[])+[r[2]for r in ty['rows']]))
  assert vals and '?'not in vals and all(isinstance(a,str)for a in vals)
  masks[k]={v:0 for v in vals};branches=[];filled=0
  # A row is the conjunction of the state and incoming port formulas.
  for j,(st,pat,v)in enumerate(ty['rows']):
   assert len(pat)==len(inp) and (st=='*'or st in lit[own])
   m=full if st=='*'else lit[own][st]
   for s,a in zip(src,pat):
    if a!='*':m&=masks[s].get(a,0)
   masks[k][v]|=m;filled|=m
   branches.append(dict(id=t+'#'+str(j),state=st,inputs=pat,out=v,active=m.bit_count()))
  gap=full^filled
  if gap:
   gaps[k]=gap.bit_count()
   for v in vals:masks[k][v]|=gap
  order.append(k);ports[k]=dict(type=t,source=ty['source'],axis=own,inputs=inp,domain=vals,rows=branches)
 visit(root,[])
 # For a partial table or alternative rows, each producer is chosen only once per trajectory.
 # Enumerate just the affected assignments to avoid incoherent reconverging alternatives.
 amb=0
 for k in order:
  seen=0
  for m in masks[k].values():amb|=m&seen;seen|=m
 def at(x):
  worlds=[({},set())]
  for k in order:
   p=ports[k];a=p['axis'];new=[]
   for m,missing in worlds:
    r={q['out']for q in p['rows'] if (q['state']=='*' or x[a]==q['state'])and
       all(v=='*'or m[s]==v for (_,s,_),v in zip(p['inputs'],q['inputs']))}
    for v in sorted(r or p['domain']):new.append(({**m,k:v},missing if r else missing|{k}))
   worlds=new
  return worlds
 missing={};multi=amb
 for k in order:
  if k in gaps:break
 else:k=None
 # Re-evaluate all directly unresolved cases, including downstream gaps masked by alternatives.
 if gaps and not amb:raise ValueError('missing cell requires explicit alternatives in domain')
 while multi:
  j=first(multi);multi&=multi-1;bit=1<<j
  ww=at(dict(zip(names,U[j])))
  for k in order:
   for v in masks[k]:masks[k][v]&=~bit
   for m,g in ww:masks[k][m[k]]|=bit
  for m,g in ww:
   for p in g:missing[p]=missing.get(p,0)|bit
 Y=masks[root].get(hit,0);N=0
 for v,m in masks[root].items():
  if v!=hit:N|=m
 assert (Y|N)==full
 good=full^N
 # Disjoint local tests are not required. Widen a seed while preserving nonempty support and safety.
 remain=good;terms=[]
 while remain:
  j=first(remain);seed=U[j];allowed=[[v]for v in seed]
  for i,k in enumerate(names):
   other=full
   for n,l in enumerate(names):
    if n!=i:other&=sum(lit[l][v]for v in allowed[n])
   allowed[i]=[v for v in dim[i]if not (other&lit[k][v]&N)]
  guard={k:a for k,a,dom in zip(names,allowed,dim)if len(a)<len(dom)}
  cover=full
  for k,a in guard.items():cover&=sum(lit[k][v]for v in a)
  assert cover&remain and not cover&N
  x=dict(zip(names,seed));m,g=at(x)[0]
  proof={k:next((r['id']for r in ports[k]['rows'] if r['out']==m[k]and (r['state']=='*'or x[ports[k]['axis']]==r['state'])and all(v=='*'or m[s]==v for (_,s,_),v in zip(ports[k]['inputs'],r['inputs']))),'OPEN') for k in order}
  terms.append(dict(id='q'+str(len(terms)+1),when=guard,states=cover.bit_count(),witness=x,signals=m,proof=proof,
    events=[k+'.'+a[0]for k,a in guard.items()if len(a)==1 and axes[k]['kind']=='fault' and a[0]!=lit_first(axes[k])],
    basis='shared:target,context,allocation,axes,ports,wires'))
  remain&=~cover
 def examples(mask):return dict(zip(names,U[first(mask)])) if mask else None
 g=dict(goal=d['goal'],context=d['context'],source=d['source'],allocation=d['allocation'],target=d['target'],axes=axes,order=order,ports=ports,wires=wires,
        shared={k:v for k,v in fan.items()if len(set(v))>1},cutsets=d.get('cutsets',True),
        Q=terms,domain=len(U),possible=Y.bit_count(),opposite=N.bit_count(),sure=good.bit_count(),both=(Y&N).bit_count(),table_gaps=gaps,
        gap_reach={k:[m.bit_count(),examples(m)]for k,m in missing.items()})
 return g,U,masks
def lit_first(a):return a['values'][0]
def rename(d):
 rng=random.Random(716)
 def mix(t):
  a=list(t.items());rng.shuffle(a);return dict(a)
 def mapping(items,prefix):
  return {k:prefix+str(i) for i,k in enumerate(mix(items))}
 a=mapping(d['axes'],'u');b=mapping(d['nodes'],'v');c=mapping(d['types'],'t')
 wires={e[0]:1 for t in d['nodes'].values()for e in t['in'].values()}
 w=mapping(wires,'w');z=copy.deepcopy(d)
 z['axes']=mix({a[k]:v for k,v in z['axes'].items()})
 z['types']=mix({c[k]:v for k,v in z['types'].items()})
 for t in z['types'].values():rng.shuffle(t['rows'])
 z['nodes']=mix({b[k]:{'type':c[v['type']],'axis':a.get(v['axis']),'in':mix({n:[w[l],b[s]]for n,(l,s)in v['in'].items()})}for k,v in z['nodes'].items()})
 z['target'][0]=b[d['target'][0]]
 return z,a,b
def describe(g):
 yield '# '+g['goal']+'　'+str(g['target'])
 yield str(g['context'])+'  '+str(g['allocation'])+'  '+str(g['source'])
 yield '## Port relations'
 yield 'Each row gives a sufficient local response. Repeated references to a port share the same value. Undefined inputs receive no nominal default.'
 for k in g['order']:
  z=g['ports'][k];yield '### '+k+'　'+str(z['source'])
  for r in z['rows']:
   a=[] if r['state']=='*'else[z['axis']+'='+r['state']]
   a +=[s+'='+val+' ['+w+']'for (w,s,_),val in zip(z['inputs'],r['inputs']) if val!='*']
   yield '- '+r['id']+'　'+(' ∧ '.join(a)or 'TRUE')+' ⇒ '+k+'='+r['out']
 yield '## Sufficient branches'
 yield 'Take the union under the common conditions of this model. The file model.json records the port rules and a feasible witness for each branch.'
 if not g['Q']:yield 'No sufficient branch was established.'
 for r in g['Q']:
  yield '- '+r['id']+'　'+(' ∧ '.join(k+'∈{'+', '.join(a)+'}'for k,a in r['when'].items())or 'TRUE')+' ⇒ '+g['target'][0]+'='+g['target'][1]+'　('+str(r['states'])+')'
def main():
 src=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]);dest.mkdir(exist_ok=False,parents=True)
 reads=[]
 def audit(e,a):
  if e=='open' and not a[2]&3:
   if Path(a[0]).resolve()!=src:raise PermissionError(a[0])
   reads.append(src.name)
 sys.addaudithook(audit)
 data=src.read_bytes();d=json.loads(data)
 g,u,m=compile_ports(d)
 put(dest/'model.json',g)
 (dest/'logic.md').write_bytes(('\n\n'.join(describe(g))+'\n').encode())
 model_sha=sha(json.dumps(g,ensure_ascii=False,separators=(',',':')).encode())
 put(dest/'seal.json',dict(model=model_sha,input=sha(data),reads=reads))
 z,a,b=rename(d);g2,u2,m2=compile_ports(z)
 remap=[list(z['axes']).index(a[k])for k in d['axes']]
 indices={tuple(t[i]for i in remap):j for j,t in enumerate(u2)}
 dif=[]
 for i,t in enumerate(u):
  j=indices[t]
  for k in g['order']:
   if any(((mask>>i)&1)!=((m2[b[k]][v]>>j)&1)for v,mask in m[k].items()):dif.append([t,k])
 put(dest/'permutation.json',dict(seed=716,axes=a,ports=b,checks=len(u)*len(m),first=dif[:1],different=len(dif),terms=len(g2['Q'])))
 assert not dif
if __name__=='__main__':main()
