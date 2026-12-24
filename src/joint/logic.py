"""Symbolic acyclic, total deterministic binary port algebra. No plant/design row product."""
from baseline_ho import DD,System,compact
from itertools import product
from copy import deepcopy
from hashlib import sha256
import json

def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)
def key(x):return sha256(js(x).encode()).hexdigest()[:16]
def sample(D,v):
 if not v:return None
 ans={}
 while v>1:
  i,c=D.nodes[v];j=next(i for i,a in enumerate(c)if a)
  k=D.keys[i];ans[k]=D.d[k][j];v=c[j]
 return {k:ans.get(k,S[0]) for k,S in D.d.items()}
def joint(D,outputs):
 return {''.join(map(str,t)):D.mul(*(v if bit else D.neg(v) for bit,v in zip(t,outputs))) for t in product([0,1],repeat=len(outputs))}
def reltest(D,K,J,design):
 # One state and one requested outcome on both sides. Works for membership predicates
 # of sets, including empty outcome sets. Design axes are eliminated only here.
 pi=lambda u:D.project_out(D.mul(K,u),frozenset(design))
 allowed={k:pi(v)for k,v in J.items()}
 changed=D.add(*(D.mul(allowed[k],pi(D.neg(v)))for k,v in J.items()))
 feas=D.add(*J.values())
 return dict(joint=allowed,differ=changed,feasible=pi(feas),feasibility_change=D.mul(pi(feas),pi(D.neg(feas))),compatible=pi(1))
def variation(D,H,inputs):
 return D.add(*(D.mul(D.project_out(v,frozenset(inputs)),D.project_out(D.neg(v),frozenset(inputs)))for v in H))
def restrict(D,assign):return D.mul(*(D.atom(k,v)for k,v in assign.items()))
def possible(D,s,x):
 a=sorted(k for k,v in s['joint'].items()if D.fix(v,x))
 return dict(joint=a,bits=[int(k[0])if len(set(k))==1 else None for k in zip(*a)]) if a else dict(joint=[],bits=[None]*len(s['names']))
def matches(data):
 out={}
 for k,n in data['nodes'].items():
  ports={e['role']:e['src']for e in n['links'].values()};rr={}
  for r in data['rules']:
   why=[]
   if n['type']not in r['types']:why.append('type')
   if set(r['pins'])!=set(ports):why.append('input roles')
   for a,s in r['when'].items():
    if n['features'].get(a)not in s:why.append(a)
   rr[r['id']]=why
  out[k]=dict(ports=ports,test=rr,accepted=[i for i in rr if not rr[i]])
 return out
class Engine:
 def __init__(self,public,request):
  self.public=public;self.ask=request
  self.audit=matches(public)
  self.g=g=System(deepcopy(public));self.D=D=g.d
  self.fields=tuple(g.h)
  self.symbols=list(g.x)+list(g.h)
  assert all(g.h[k]==[0,1]for k in self.fields)
  self.wires={k:g.backward(k,{})for k in g.order}
  self.external={'phi':D.atom(g.pin(g.root),1)}
  self.observed=set();self.local={}
  for name,f in request['readout'].items():self.external[name]=self.literal(f)
  for name,items in request['process'].items():
   self.local[name]=D.mul(*(self.literal(e)for e in items))
   self.external[name]=D.mul(self.external['phi'],self.local[name])
  self.outputs={k:self.sub(v,set())for k,v in self.external.items()}
  self.contexts={h:self.context(h) for h in g.h}
  self.reductions={};self.explanations={};self.views={};self.families={}
  self.branches=self.derive({})
 def literal(self,entry):
  t,k,*args=entry
  if t=='state':return self.D.atom(k,args[0])
  if t=='input':
   k,=[v['src']for v in self.public['nodes'][k]['links'].values()if v['role']==args[0]]
  elif t!='signal':raise ValueError(t)
  self.observed.add(k)
  return self.D.atom(self.g.pin(k),args[-1])
 def sub(self,u,keep):
  for k in reversed(self.g.order):
   if k not in keep:u=self.g.patch(u,k,self.g.gate[k])
  return u
 def context(self,h):
  g=self.g;D=self.D
  U,L,inp,out=g.scope(h)
  assert U
  inside=L&self.observed;B=sorted(out|inside)
  H={k:self.sub(v,set(B))for k,v in self.external.items()};T={}
  for k,u in H.items():
   assert h not in g.support(u)and g.support(u)&g.z<={g.pin(v) for v in B}
   for port in B:u=g.patch(u,port,self.wires[port])
   assert u==self.outputs[k]
   T[k]=u
  R=D.mul(*(D.neg(D.op('^',D.atom(g.pin(k),1),self.wires[k]))for k in B))
  return dict(U=sorted(U),L=sorted(L),inputs=sorted(inp),out=sorted(out),internal=sorted(inside),B=B,boundary=B,
    range='conservative full binary product before local substitution',H=H,T=T,R=R,
    local={k:g.gate[k]for k in sorted(L)},references={k:[r for r in g.rows[k]if r[4]==h]for k in sorted(U)})
 def trace(self,w):
  if not w:return None
  D=self.D;g=self.g;v={k:w[k]for k in self.symbols};y={k:D.fix(z,v)for k,z in self.wires.items()}
  allvals={**v,**{g.pin(k):t for k,t in y.items()}}
  rows={k:[i for i,r in enumerate(g.rows[k])if D.fix(r[0],allvals)] for k in g.order}
  return dict(input=v,ports=y,active=rows)
 def box(self,cond):
  D=self.D
  return D.mul(*(D.add(*(D.atom(k,t)for t in a)) for k,a in cond.items()))
 def cover(self,tag,u,known):
  D=self.D;g=self.g
  token=tag+'_'+str(u)+'_'+key(known)
  prefix=restrict(D,known)
  assert not (self.g.support(u)&set(known))
  if token in self.reductions:return self.reductions[token]
  assert not g.support(u)&g.z
  remain=u;terms=[];log=[]
  while remain:
   seed=sample(D,D.mul(remain,prefix))
   cond={k:[seed[k]] for k in self.symbols if k in g.support(u)}
   start=cond.copy();tests=[]
   for k in list(cond):
    others={a:b for a,b in cond.items()if a!=k}
    r=self.box(others);assert D.mul(r,D.atom(k,seed[k])) and not D.mul(r,D.atom(k,seed[k]),D.neg(u))
    add=[];denied=[]
    for v in D.d[k]:
     if v==seed[k]:continue
     counter=D.mul(prefix,r,D.atom(k,v),D.neg(u))
     if counter:denied.append(dict(value=v,opposite=counter,witness=self.trace(sample(D,counter))))
     else:add.append(v)
    allowed=[t for t in D.d[k]if t in [seed[k]]+add]
    if len(allowed)==len(D.d[k]):del cond[k]
    else:cond[k]=allowed
    tests.append(dict(variable=k,rest=r,seedValue=seed[k],allowed=allowed,refused=denied))
   f=self.box(cond);assert D.mul(f,remain) and not D.mul(f,D.neg(u))
   name=tag+str(len(terms)+1)
   active={k:[]for k in g.order}
   for k in g.order:
    for j,row in enumerate(g.rows[k]):
     if D.mul(prefix,f,self.sub(row[0],set())):active[k].append(j)
   terms.append(dict(id=name,when=cond,root=f,basis=token,reachableRows=active))
   log.append(dict(id=name,start=start,example=self.trace(seed),checks=tests))
   remain=D.mul(remain,D.neg(f))
  assert D.add(*(a['root'] for a in terms))==u
  self.explanations[token]=log;self.reductions[token]=terms
  return terms
 def derive(self,known):
  """Synthesize all conditions afresh for this evidence prefix. Track q_i AND P_j."""
  fk=key(known)
  if fk in self.families:return self.families[fk]['branches']
  D=self.D;g=self.g
  effective={p:D.fix(g.gate[p],known)for p in g.order}
  def fresh(u):
   for p in reversed(g.order):u=g.patch(u,p,effective[p])
   return D.fix(u,known)
  obs={k:fresh(v)for k,v in self.external.items()}
  assert obs=={k:D.fix(v,known)for k,v in self.outputs.items()}
  branches={'phi':self.cover('q',obs['phi'],known)}
  pieces={};P={}
  for k in self.local:
   local=P[k]=fresh(self.local[k]);pieces[k]=[]
   for q in branches['phi']:
    z=D.mul(q['root'],local)
    pieces[k].append(dict(system=q['id'],root=z,feasible=bool(z),seed=self.trace(sample(D,D.mul(z,restrict(D,known))))))
   total=D.add(*(p['root']for p in pieces[k]));assert total==obs[k]
   branches[k]=[dict(row,parents=[p['system']for p in pieces[k]if D.mul(p['root'],row['root'])])for row in self.cover(k,total,known)]
  for k in self.ask['readout']:branches[k]=self.cover(k,obs[k],known)
  self.families[fk]=dict(evidence=known.copy(),effective=effective,roots=obs,P=P,pieces=pieces,branches=branches,
    unclassified=D.mul(obs['phi'],D.neg(D.add(*(obs[z]for z in self.ask.get('partition',[]))))) if self.ask.get('partition')else None)
  return branches
 def snapshot(self,names,known):
  sid=key([names,known])
  if sid in self.views:return sid
  D=self.D;g=self.g
  terms=self.derive(known)
  used=self.families[key(known)]['roots'];v=[used[k]for k in names]
  J=joint(D,v);t=reltest(D,restrict(D,known),J,self.fields)
  assert t['compatible']==t['feasible']==1
  sure={k:[D.neg(D.project_out(z,frozenset(self.fields))),D.neg(D.project_out(D.neg(z),frozenset(self.fields)))]for k,z in zip(names,v)}
  diff={};down={};raw={}
  for h in self.fields:
   H=self.contexts[h]
   free={g.pin(p)for p in H['B']}
   local=variation(D,[D.fix(H['H'][k],known) for k in names],free)
   down[h]=D.project_out(local,frozenset(self.fields))
   raw[h]=D.add(*(D.diff(u,h) for u in v))
   diff[h]=D.project_out(raw[h],frozenset(self.fields))
   assert not D.mul(diff[h],D.neg(down[h]))
  assert D.add(*diff.values())==t['differ']
  cut={k:joint(D,[a['H'][v]for v in names]) for k,a in self.contexts.items()}
  self.views[sid]=dict(t,names=names,known=known.copy(),byKey=diff,roots=dict(zip(names,v)),raw=raw,sure=sure,
    branches={k:terms[k]for k in names},family=key(known),interface=down,externalRelation=cut,substitutedRelation=J,
    downstream=D.add(*down.values())if down else None)
  return sid
 def distinguish(self,s,h,x):
  D=self.D;v=D.mul(s['raw'][h],restrict(D,s['known']),restrict(D,x or {}))
  w=sample(D,v);d={k:w[k]for k in self.fields};st={k:w[k]for k in self.g.x}
  a={**d,h:0};b={**d,h:1}
  O=lambda z:[D.fix(self.outputs[k],{**st,**z})for k in s['names']]
  assert O(a)!=O(b)
  return dict(x=st,d0=a,d1=b,o0=O(a),o1=O(b),before=self.trace({**st,**a}),after=self.trace({**st,**b}))
 def export(self):
  g=self.g;D=self.D
  return dict(variables=D.keys,domains=D.d,nodes=D.nodes,ports=self.wires,root=g.root,inputs=g.x,fields=g.h,
   declaration=self.ask,graph={k:sorted(u)for k,u in g.pred.items()},order=g.order,criteria=self.external,local=self.local,
   gate=g.gate,rows=g.rows,applicability=self.audit,contexts=self.contexts,outputs=self.outputs,branches=self.branches,
   snapshots=self.views,families=self.families,reductions=self.explanations,
   expressions={k:compact(D,v)for k,v in self.outputs.items()})
