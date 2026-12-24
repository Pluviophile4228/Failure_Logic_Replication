# Run in replay/ with Python 3.12. No dependencies or writes.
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
    def scope(self,k):
        # Grow the local region to include all users of one design field.
        users={p for p in self.order if k in self.support(self.gate[p])}
        a=set(users)
        b=set(users)
        for p in reversed(self.order):
            if p in a:a.update(self.pred[p])
        for p in self.order:
            if self.pred[p]&b:b.add(p)
        region=a&b
        incoming=set().union(*(self.pred[p] for p in region))-region
        outgoing={p for p in region if p==self.root or any(
            p in self.pred[q] for q in self.order if q not in region)}
        return users,region,incoming,outgoing
    def verify_context(self,h,verbose=True):
        D=self.d
        users,region,inputs,B=self.scope(h)
        H=self.backward(self.root,{p:0 for p in B})
        assert h not in self.support(H)
        assert self.support(H)&self.z<={self.pin(p) for p in B}
        f=H
        for p in sorted(B):f=self.patch(f,p,self.backward(p,{}))
        assert f==self.backward(self.root,{})
        if verbose:
            print('field',h,'owners',sorted(users),'in',sorted(inputs),'out',sorted(B))
            print(' H1',compact(D,H))
            print(' exactly affected',compact(D,D.project_out(D.diff(f,h),frozenset(self.h))))
        return H
    def count(self,node):
        return self.d.count(node,len(self.x))

def answer(g,V,x,get):
    # Free binary fields, fixed within a design. Only request a remaining dependency.
    D=g.d
    expr=tuple(D.fix(v,x) for v in V)
    keys=[]
    while any(v>=2 for v in expr):
        deps=set().union(*(g.support(v) for v in expr))
        h=next((k for k in g.h if k not in keys and k in deps),None)
        if h is None:return 'OPEN',keys
        keys.append(h)
        a=get(h)
        if a is not None:expr=tuple(D.at(v,h,a) for v in expr)
    return ('YES' if expr[0] else 'NO'),keys
