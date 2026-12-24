"""Independent interpreter of sealed port equations. No code sharing with generator."""
from pathlib import Path
from itertools import product
from collections import defaultdict,Counter
import hashlib,sys,json,csv,gzip,io
def js(a):return json.dumps(a,ensure_ascii=False,separators=(',',':'))
def dump(file,x):file.write_bytes(js(x).encode())
def zipped(key):
 return io.TextIOWrapper(gzip.GzipFile(filename='',fileobj=(out/key).open('xb'),mode='wb',mtime=0,compresslevel=3),encoding='utf8',newline='')
def first(m):return (m&-m).bit_length()-1
def project(m,events):
 # Every subset of a feasible actual set; retain first of each kind.
 i=m
 while True:
  yield i
  if not i:break
  i=(i-1)&m
src=Path(sys.argv[1]);out=Path(sys.argv[2])
b=src.read_bytes();assert hashlib.sha256(b).hexdigest()==json.loads((out/'seal.json').read_bytes())['model']
g=json.loads(b);axes=g['axes'];dims=list(axes);states=[d['values'] for d in axes.values()]
port,required=g['target'];steps=g['order']
forms=[(k,g['ports'][k],{})for k in steps]
def forward(x):
 paths=[({},{},[])]
 for k,p,cache in forms:
  fresh=[]
  for m,proof,missing in paths:
   vals=tuple(m[w[1]]for w in p['inputs']);st=x.get(p['axis']);key=(st,vals)
   if key not in cache:
    rows=[(r['out'],r['id'])for r in p['rows']if r['state']in ('*',st) and all(t in ('*',v)for t,v in zip(r['inputs'],vals))]
    cache[key]=rows or [(y,'?')for y in p['domain']]
   for y,r in cache[key]:
    fresh.append(({**m,k:y},{**proof,k:r},missing+[k]if r=='?'else missing))
  paths=fresh
 return paths
def describe(x):
 paths=forward(x);allv={k:sorted({p[k]for p,_,_ in paths})for k in steps}
 obs=allv[port];yy=required in obs;nn=any(a!=required for a in obs)
 return dict(x=x,ports={k:v[0]if len(v)==1 else '?'for k,v in allv.items()},
   ref=obs[0] if len(obs)==1 else '?',Y=int(yy),N=int(nn),
   gap=sorted({k for _,_,gaps in paths for k in gaps}),alternatives=len(paths))
E=[(k,v) for k,a in axes.items() if a['kind']=='fault'for v in a['values'][1:]]
external=[k for k in dims if axes[k]['kind']!='fault']
U=list(product(*states));full=(1<<len(U))-1
lit={k:{v:0 for v in a['values']} for k,a in axes.items()}
for j,z in enumerate(U):
 for k,v in zip(dims,z):lit[k][v]|=1<<j
def exact(mask):
 if not mask:return None
 j=first(mask);x=dict(zip(dims,U[j]));return dict(row=j,x=x,propagation=forward(x))
def guard(r,skip=None):
 m=full
 for k,vals in r['when'].items():
  if k!=skip:m&=sum(lit[k][v] for v in vals)
 return m
rr=g['Q'];matches=[guard(r)for r in rr];Q=0;twice=0
for m in matches:twice|=Q&m;Q|=m
Y=N=G=0;ext=defaultdict(list);num=0
with zipped('states.jsonl.gz')as w:
 for j,z in enumerate(U):
  x=dict(zip(dims,z));r=describe(x);m=1<<j
  if r['Y']:Y|=m
  if r['N']:N|=m
  if r['gap']:G|=m
  w.write(js({**r,'Q':int(bool(Q&m))})+'\n')
  key=tuple(x[k]for k in external)
  ext[key].append((sum(1<<i for i,(k,v) in enumerate(E) if x[k]==v),j))
assert Y|N==full
sure=Y&~N; definite=N&~Y;openboth=Y&N&G
res=dict(domain=len(U),possible=Y.bit_count(),opposite=N.bit_count(),sure=sure.bit_count(),
  both=(Y&N).bit_count(),missing_ambiguous=openboth.bit_count(),documented_ambiguous=(Y&N&~G).bit_count(),
  Q=Q.bit_count(),relations=len(rr),false_positive=(Q&N).bit_count(),miss=(sure&~Q).bit_count(),
  possible_unexplained=(Y&~Q).bit_count(),first_false=exact(Q&N),first_miss=exact(sure&~Q),first_ambiguous=exact(Y&N),events=['.'.join(x) for x in E])
rows=[]
for r,m in zip(rr,matches):
 sole=m&~twice;detail=[]
 for k in r['when']:
  bigger=guard(r,k)&~m
  bad=bigger&definite;unknown=bigger&openboth;alt=bigger&Y&N&~G
  status='COUNTER'if bad else 'DESIGN_ALTERNATIVE' if alt else 'MISSING_ONLY' if unknown else 'REDUNDANT'
  detail.append(dict(drop=k,added=bigger.bit_count(),status=status,negative=bad.bit_count(),unresolved=unknown.bit_count(),example=exact(bad or alt or unknown or bigger)))
 rows.append(dict(id=r['id'],support=m.bit_count(),wrong=(m&N).bit_count(),example=exact(m),removed_misses=sole.bit_count(),first_missing=exact(sole),relax=detail))
 assert m and not m&N
res.update(removal_detected=sum(bool(r['removed_misses'])for r in rows),relax=Counter(v['status']for r in rows for v in r['relax']))
dump(out/'mutations.json',rows)
if g.get('cutsets',True):
 assert len(E)<=16,'finite fault limit'
 summary=Counter();minimal=[]
 with zipped('candidates.csv.gz')as w:
  t=csv.writer(w);t.writerow('events status minimal fixed count witness negative missing drops'.split())
  for key,actual in ext.items():
   cases=defaultdict(list);context=dict(zip(external,key))
   for f,j in actual:
    for a in project(f,E):cases[a].append(j)
   yes=set();st={}
   for mask,js_ in cases.items():
    no=next((j for j in js_ if ((definite|(Y&N&~G))>>j)&1),None)
    lack=next((j for j in js_ if (openboth>>j)&1),None)
    ans='INSUFFICIENT'if no!=None else 'UNRESOLVED' if lack!=None else 'SUFFICIENT'
    st[mask]=(ans,no,lack)
    if ans=='SUFFICIENT':yes.add(mask)
   for mask in range(1<<len(E)):
    js_=cases.get(mask,[]);ans,no,lack=st.get(mask,('INFEASIBLE',None,None))
    drop={'.'.join(e):st[mask^(1<<i)] for i,e in enumerate(E) if (mask>>i)&1} if mask in yes else {}
    mini=mask in yes and all(a[0]!='SUFFICIENT' for a in drop.values())
    events=['.'.join(e) for i,e in enumerate(E) if (mask>>i)&1]
    if mini:minimal.append([context,events])
    summary[ans]+=1
    t.writerow(['|'.join(events),ans,int(mini),js(context),len(js_),js_[0]if js_ else None,no,lack,js(drop)])
 res.update(candidates=summary,minimal=minimal)
dump(out/'audit.json',res)
assert not res['miss'] and not res['false_positive'] and g['sure']==res['sure'] and g['possible']==res['possible']
