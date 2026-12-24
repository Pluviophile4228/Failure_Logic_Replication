# Invoked by run.py with the K records directory and a fresh output folder.
import sys, json
from functools import cache
from pathlib import Path
from math import prod

class DD:
    # Reduced ordered multi-valued decision diagrams. Terminals 0 and 1.
    def __init__(self, domains):
        self.d = domains
        self.keys = list(domains)
        self.n = len(self.keys)
        self.nodes = [(self.n,()), (self.n,())]
        self.unique = {}
    def mk(self,i,kids):
        kids=tuple(kids)
        assert len(kids)==len(self.d[self.keys[i]])
        if len(set(kids))==1: return kids[0]
        key=(i,kids)
        if key not in self.unique:
            self.unique[key]=len(self.nodes)
            self.nodes.append(key)
        return self.unique[key]
    def atom(self,k,v):
        assert v in self.d[k]
        return self.mk(self.keys.index(k),[int(t==v) for t in self.d[k]])
    @cache
    def op(self,tag,a,b):
        if a<2 and b<2: return {'&':a&b,'|':a|b,'^':a^b}[tag]
        if a==b: return 0 if tag=='^' else a
        if tag=='&' and not min(a,b):return 0
        if tag=='|' and 1 in (a,b):return 1
        i,x=self.nodes[a]; j,y=self.nodes[b]; t=min(i,j)
        return self.mk(t,(self.op(tag,x[l] if t==i else a,y[l] if t==j else b)
                          for l in range(len(self.d[self.keys[t]]))))
    def neg(self,a):return self.op('^',a,1)
    def fold(self,tag,items):
        v=int(tag=='&')
        for b in items:v=self.op(tag,v,b)
        return v
    def mul(self,*xs):return self.fold('&',xs)
    def add(self,*xs):return self.fold('|',xs)
    @cache
    def at(self,node,k,v):
        i,x=self.nodes[node]
        if i>self.keys.index(k):return node
        if self.keys[i]==k:return x[self.d[k].index(v)]
        return self.mk(i,(self.at(c,k,v) for c in x))
    def diff(self,node,k):
        assert self.d[k]==[0,1]
        return self.op('^',self.at(node,k,0),self.at(node,k,1))
    @cache
    def count(self,node,limit,i=0):
        t,kids=self.nodes[node]
        if node>=2:assert t<limit
        factor=prod(len(self.d[k]) for k in self.keys[i:min(t,limit)])
        if node<2:return factor*node
        return factor*sum(self.count(c,limit,t+1) for c in kids)
    @cache
    def project_out(self,r,remove):
        if r<2:return r
        i,sons=self.nodes[r]
        out=[self.project_out(u,remove) for u in sons]
        return self.add(*out) if self.keys[i] in remove else self.mk(i,out)
    def fix(self,r,w):
        for k,v in w.items():r=self.at(r,k,v)
        return r

from itertools import product

def read(path):return json.loads(Path(path).read_bytes())

def prepare(d,merge=True):
    # Input is a public model only. Binary, acyclic, deterministic cases.
    fields={k:r['domain'] for k,r in d['fields'].items()}
    axes={k:r['values'] for k,r in d['axes'].items()}
    rules=d['rules']
    for r in rules:
        for st in r.get('catalogStates',[]):
            missing={t for t in product('01',repeat=len(r['pins'])) if not any(
                u in (st,'*') and all(c in ('*',v) for c,v in zip(p,t,strict=True))
                for u,p,y in r['rows'])}
            while missing:
                pat=list(min(missing))
                for i in r.get('coalesce',[]) if merge else []:
                    pattern=pat.copy()
                    pattern[i]='*'
                    cube=set(product(*('01' if v=='*' else v for v in pattern)))
                    if cube<=missing:pat=pattern
                missing-=set(product(*('01' if v=='*' else v for v in pat)))
                key='|'.join([r['id'],st,''.join(pat)])
                fields[key]=[0,1]
                r['rows'].append([st,pat,key])
    # Normalize rule applicability into positive and negative field literals.
    candidates={}
    for k,b in d['nodes'].items():
        roles={p['role']:p for p in b['links'].values()}
        assert len(roles)==len(b['links'])
        candidates[k]=[]
        for r in rules:
            if b['type'] not in r['types'] or set(r['pins'])-roles.keys():continue
            if any(not p['enabled'] and name not in r['pins'] for name,p in roles.items()):continue
            req=[(p['enabled'],[int(name in r['pins'])]) for name,p in roles.items() if p['enabled']]
            for attr,values in r['when'].items():
                if attr in b.get('bindings',{}):req.append((b['bindings'][attr],values))
                elif b['features'].get(attr) not in values:break
            else:
                candidates[k].append((r,req,[roles[n]['src'] for n in r['pins']]))
                if r.get('events') and b.get('catalog'):
                    b['axis']=b['asset']
                    vals=['ok']+[v for v in b['catalog'] if v in r['events']]
                    existing=axes.setdefault(b['axis'],vals)
                    assert existing==vals
    assert not set(fields)&set(axes)
    return axes,fields,candidates

def compact(D,u):
    if u<2:return str(u)
    i,kids=D.nodes[u]
    field=D.keys[i]
    terms=[]
    for child in sorted(set(kids)-{0}):
        vals=[str(x) for x,c in zip(D.d[field],kids) if c==child]
        cond=field+'='+('/'.join(vals))
        terms.append(cond if child==1 else cond+' & ('+compact(D,child)+')')
    return ' OR '.join(terms)

class System:
    def __init__(self,d,merge=True):
        axes,fields,candidates=prepare(d,merge)
        # Independent of the file's preselected target. These tests have one criterion.
        goal=d['goal']
        services={r['id']:r for r in d['services']}
        ids=[k for k,v in services.items() if v['function']==goal['function']]
        for k in ids:
            ids.extend(t for t in services[k]['implements'] if t not in ids)
        sources=set()
        for k in ids:
            v=services[k]['bearer']
            if v:sources.update([v] if isinstance(v,str) else v)
        obs={p['owner'] for p in d['ports'].values() if p['direction']=='in'
             and p['quantity']==goal['quantity'] and d['objects'][p['owner']]==goal['receiver_type']}
        self.root,=[o for o in obs if sources & {v['src'] for v in d['nodes'][o]['links'].values()}]
        self.x=axes
        self.h=fields
        self.pred={k:{s for r,w,src in rr for s in src} for k,rr in candidates.items()}
        order=[]
        def walk(p,seen):
            if p in order:return
            assert p not in seen
            for q in sorted(self.pred[p]):walk(q,seen|{p})
            order.append(p)
        walk(self.root,set())
        self.order=order
        self.producers=[p for p in order[:-1] if self.pred[p]]
        self.pin=lambda p:'@'+p
        self.d=D=DD({**axes,**fields,**{self.pin(p):[0,1] for p in order}})
        self.z=frozenset(self.pin(p) for p in order)
        self.gate={}
        self.rows={}
        for k in order:
            axis=d['nodes'][k]['axis']
            one=zero=covered=0
            self.rows[k]=[]
            for r,req,sources in candidates[k]:
                guard=D.mul(*(D.add(*(D.atom(i,v) for v in vs)) for i,vs in req))
                if not guard:continue
                assert not D.mul(guard,covered)
                covered=D.add(covered,guard)
                for st,pattern,y in r['rows']:
                    if st!='*' and st not in axes[axis]:continue
                    g=guard if st=='*' else D.mul(guard,D.atom(axis,st))
                    for v,s in zip(pattern,sources,strict=True):
                        if v!='*':g=D.mul(g,D.atom(self.pin(s),int(v)))
                    if not g:continue
                    val=int(y) if y in ('0','1') else D.atom(y,1)
                    one=D.add(one,D.mul(g,val))
                    zero=D.add(zero,D.mul(g,D.neg(val)))
                    self.rows[k].append((g, r['id'],st,''.join(pattern),y,r['basis']))
            assert covered==1 and zero==D.neg(one),k
            self.gate[k]=one
        self.normal=dict.fromkeys(self.producers,1)
    @cache
    def support(self,f):
        if f<2:return frozenset()
        D=self.d
        t,kids=D.nodes[f]
        return frozenset([D.keys[t]]).union(*(self.support(c) for c in kids))
    def patch(self,f,p,v):
        # Shannon substitution. Every occurrence of the same output changes together.
        D=self.d
        s=self.pin(p)
        if s not in self.support(f):return f
        return D.add(D.mul(D.at(f,s,1),v),D.mul(D.at(f,s,0),D.neg(v)))
    def backward(self,p,keep):
        # keep[q]=1 uses q's equation. Zero leaves one free shared output.
        D=self.d
        f=D.atom(self.pin(p),1)
        for k in reversed(self.order):
            z=self.pin(k)
            if z not in self.support(f):continue
            g=keep.get(k,1)
            if not g:continue
            v=self.gate[k]
            if g!=1:v=D.add(D.mul(g,v),D.mul(D.neg(g),D.atom(z,1)))
            f=self.patch(f,k,v)
        return f
    def targets(self,O,keep):
        return tuple(self.backward(p,keep) for p in O)
    def varies(self,V,keys,drop):
        D=self.d
        # For a fixed state and design, can free values change a requested bit?
        b=D.add(*(D.mul(D.project_out(f,keys),D.project_out(D.neg(f),keys)) for f in V))
        return D.project_out(b,drop)
    def count(self,node):
        return self.d.count(node,len(self.x))

base=Path(__file__).resolve().parents[1]/'models/K'
observations=[]; deltas=[]; results=[]
source=Path(sys.argv[1]); out=Path(sys.argv[2]);out.mkdir(parents=True)
file=['727f06719540','16e922fdc450','71448de55dce','2cba48ce6e29','66d23a42b7fc']
cases=['a057405342','2e90a6ef7a','167596f063','31257e5f22','e8499e8a8e']
scopes=[['phi','phi_C1','phi_C1_C2'],['phi','phi_chi','phi_port'],['phi','phi_chi','phi_port'],['phi','phi_chi','phi_port'],['phi','phi_chi','phi_port']]
def symbolic(i,G):
 D=G.d; fixed=set(G.h);drop=frozenset(fixed)
 phi=G.backward(G.root,{})
 if i==0:
  full=[(phi,),(phi,G.backward('C1',{})),(phi,G.backward('C1',{}),G.backward('C2',{}))]
  return full, [G.varies(v,drop,frozenset()) for v in full]
 if i in (1,2):
  port='CTRL';h=G.backward(G.root,{port:0});f=G.backward(port,{})
  P=D.mul(D.atom('HPS','ok'),D.atom('Actuation',['','Loss_Braking','Untimely_Braking'][i]), D.atom('@CTRL',int(i==1)))
 else:
  port='general';h=G.backward(G.root,{port:0});f=G.backward(port,{})
  P=D.mul(D.atom('extend','zero'), D.atom('@general',1))
 subsets=[(h,),(h,D.mul(h,P)),(h,D.atom('@'+port,1))]
 full=[tuple(G.patch(w,port,f) for w in a) for a in subsets]
 diff=[G.varies(v,drop,frozenset()) for v in full]
 if i in (1,2):
  # Under shared x: locally free interface sensitivity plus achievable variation.
  B=G.varies((f,),drop,frozenset())
  H=[D.add(*(D.diff(w,'@CTRL') for w in a)) for a in subsets]
  print('H-sensitive, producer-uncertain', [G.count(a) for a in H],G.count(B))
  assert [D.mul(a,B) for a in H] == diff
 else:
  # Relative to both valves as a joint region; no free response assumption upstream of general.
  h2=G.backward(G.root,{'extend':0})
  ext=G.backward('extend',{})
  val=D.atom('@general',1)
  for j,pred in enumerate([(h2,),(h2,D.mul(h2,val,D.atom('extend','zero'))),(h2,val)]):
   assert all(not fixed&G.support(w) for w in pred)
   assert tuple(G.patch(G.patch(w,'general',f),'extend',ext) for w in pred)==full[j]
 return full,diff
def reference(i,r):
 p={a:int(t) for a,t in r['ports'].items()};x=r['x'];v=p['OUT']
 if i==0:return [(v,),(v,p['C1']),(v,p['C1'],p['C2'])]
 if i==1:chi=v and p['CTRL'] and x['Actuation']=='Loss_Braking' and p['HPS'] and not p['Actuation'] and not p['Wheels']
 if i==2:chi=v and not p['CTRL'] and x['Actuation']=='Untimely_Braking' and p['HPS'] and p['Actuation'] and p['Wheels']
 if i in (3,4):chi=v and p['general'] and x['extend']=='zero' and not p['extend']
 return [(v,),(v,int(chi)),(v,p['CTRL' if i<3 else 'general'])]
count=checks=0
tasks=[]
for i,u in enumerate(file):
 d=read(base/'public'/(u+'.json'))
 d.pop('target')
 g=System(d);V,delta=symbolic(i,g)
 print(u,g.count(1),[g.count(v) for v in delta])
 for label,t in zip(scopes[i],delta):print(label,compact(g.d,t))
 results.append([file[i],cases[i],g.count(1),[g.count(v)for v in delta]])
 tasks.append((i,g,V,delta))
for i,g,V,delta in tasks:
 a=source/'runs'/cases[i]; b=read(a/'before.json')
 rows=[read(a/str(j)/'states.json')[:b['length']] for j in range(len(b['designs']))]
 for j,rr in enumerate(zip(*rows)):
  x=rr[0]['x']
  assert all(r['x']==x and r['kind']=='X' and len(r['traces'])==1 for r in rr)
  R=[reference(i,r) for r in rr]
  for m,des in enumerate(b['designs']):
   assert R[m]==[tuple(g.d.fix(w,{**x,**des}) for w in v) for v in V]
   observations.append(dict(model=file[i],trial=cases[i],x=x,d=des,scopes=scopes[i],outputs=R[m]))
   count+=1
  assert [len(set(col))>1 for col in zip(*R)]==[g.d.fix(u,x) for u in delta]
  deltas.append(dict(model=file[i],x=x,flags=[g.d.fix(u,x)for u in delta]))
  checks+=1
print('total state-design',count,'state group count',checks,'scope/design comparisons:',count*3,'difference checks',checks*3)

for k,v in dict(pairs=observations,changes=deltas,totals=dict(models=results,pairs=count,states=checks,vectors=count*3,comparisons=checks*3)).items():
 (out/(k+'.json')).write_bytes(json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
