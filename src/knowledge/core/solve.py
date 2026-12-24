import random
"""Finite, goal-first matching. Access to dossiers only via one request/one reply."""
import itertools as it, json, sys, hashlib, copy, os, importlib.util
from pathlib import Path
from collections import defaultdict,Counter
def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def send(x):print(js(x),flush=True)
def write(p,b):
 with p.open('xb')as fp:fp.write(b if isinstance(b,bytes)else b.encode())
def dump(p,x):write(p,js(x))
def sha(b):return hashlib.sha256(b).hexdigest()
def product(axes):
 for vals in it.product(*axes.values()):yield dict(zip(axes,vals))
def locate(d):
 goal=d['goal'];s={a['id']:a for a in d['services']}
 found=[k for k,v in s.items()if v['function']==goal['function']]
 for a in found:
  for b in s[a]['implements']:
   if b in s and b not in found:found.append(b)
 devices=[v for k in found for v in ([s[k]['bearer']]if type(s[k]['bearer'])==str else s[k]['bearer']or [])]
 ends=[k for k,p in d['ports'].items()if p['quantity']==goal['quantity']and d['objects'].get(p['owner'])==goal['receiver_type'] and p['direction']=='in']
 todo=ends[:];edges=[];choices={};needs=[]
 for k in todo:
  for e in d['relations']:
   if k not in e['dst']or e in edges:continue
   edges.append(e)
   for a in e['src']:
    if a not in todo:todo.append(a)
   if len(e['src'])>1 and e['id']not in d['contracts']:
    needs.append(dict(inputs=e['src'],out=k,relation=e['id'],question=f"给定 {e['src']} 相同的输入和运行状态，{k} 在规定时刻或窗口内的允许输出是什么？"))
 for q in d.get('selectors',[]):
  a=[e for e in edges if e['id']in q['alternatives']]
  if not a:continue
  yes=[e['id']for e in a if (g:=e.get('guard'))and g['key']in d['scene']and d['scene'][g['key']]==g['value']]
  choices[q['control']]=dict(candidates=[e['id'] for e in a],selected=yes[0] if len(yes)==1 else None,reason='guard'if len(yes)==1 else 'no unique proven guard')
 return dict(service=found,bearers=devices,receivers=ends,upstream=todo,relations=edges,choices=choices,questions=needs)
def active(pat,state,seq):
 return pat[0]in ('*',state)and all(a in ('*',v) for a,v in zip(pat[1],seq))
def holes(rule):
 # Compress a missing binary rectangle only if the public contract declares invariance.
 for st in rule.get('catalogStates',[]):
  left={s for s in it.product('01',repeat=len(rule['pins']))if not any(active(r,st,s)for r in rule['rows'])}
  while left:
   box=list(min(left))
   for i in rule.get('coalesce',[]):
    new=box[:];new[i]='*'
    if set(it.product(*['01'if c=='*'else c for c in new]))<=left:box=new
   left-=set(it.product(*['01'if c=='*'else c for c in box]))
   yield st,box
def catalog(d):
 fields=copy.deepcopy(d['fields'])
 for r in d['rules']:
  for state,pat in holes(r):
   key='|'.join((r['id'],state,''.join(pat)))
   users={k:[(i,p['src'])for i,p in b['links'].items()] for k,b in d['nodes'].items() if b['type']in r['types']}
   if users:fields[key]=dict(domain=[0,1],users=users,cell=[r['id'],state,pat],prompt=f"{list(users)} 的 {state} 状态，{list(zip(r['pins'],pat))} 时输出取何值？")
 return fields
def choose(d,f,cat,loose=False):
 nodes={};types={};audit={};axes=copy.deepcopy(d['axes']);openlist={}
 for k,b in d['nodes'].items():
  attr=b['features'].copy()
  for p,v in b.get('bindings',{}).items():attr[p]=f[v]
  links={p['role']:(n,p['src']) for n,p in b['links'].items()if p.get('enabled')is None or f[p['enabled']]}
  cand=[];test={}
  for r in d['rules']:
   why=[]
   if b['type']not in r['types']:why.append('type')
   if set(r['pins'])!=set(links):why.append('interface')
   if not loose:
    why.extend(i for i,V in r['when'].items() if attr.get(i)not in V)
   test[r['id']]=why
   if not why:cand.append(r)
  cand.sort(key=lambda r:r['id'])
  mode='MATCH'if len(cand)==1 else 'MISSING'if not cand else 'AMBIGUOUS'if loose else 'CHECK_OVERLAP'
  pins=cand[0]['pins']if cand else list(links)
  rows=[];ev=set();used=[]
  if mode!='AMBIGUOUS':
   for r in cand:
    val=r['rows']+[[s,p,str(f[i])]for i,c in cat.items()if 'cell'in c for name,s,p in [c['cell']]if name==r['id']]
    for st,seq,out in val:rows.append([st,[seq[r['pins'].index(n)]for n in pins],out])
    ev.update(r.get('events',[]));used.append(r['id'])
  axis=b.get('axis')
  if ev and b.get('catalog'):
   axis=b['asset'];allowed=[v for v in b['catalog']if v in ev]
   axes[axis]=dict(values=['ok']+allowed,kind='fault',source=','.join(used))
   rows=[r for r in rows if r[0]in ['ok','*']+allowed]
  ins={links[n][0]:[k+'@'+links[n][0],links[n][1]] for n in pins}
  audit[k]=dict(type=b['type'],features=attr,pins=pins,test=test,used=used,mode=mode)
  if not rows:openlist[k]=dict(mode=mode,inputs=ins,output=b.get('quantity'),need='请给出该设备在上述联合输入与状态下的输出关系。')
  nodes[k]=dict(type=k,axis=axis,**{'in':ins})
  types[k]=dict(inputs=list(ins),domain=['0','1'],rows=rows,source=' / '.join(r['id']+' '+r['basis']for r in cand)or mode)
 return dict(goal=d['goal']['function'],context=d['context'],source=d['source'],allocation=d['services'],target=d['target'],axes=axes,types=types,nodes=nodes),audit,openlist
def measure(g,U,masks,check):
 order=g['order'];axes=g['axes'];ports=g['ports'];out,hit=g['target']
 records=[];by=defaultdict(list)
 events=[k+'.'+a for k,s in axes.items()if s['kind']=='fault'for a in s['values'][1:]]
 for ix,t in enumerate(U):
  x=dict(zip(axes,t));ext={k:x[k] for k,a in axes.items()if a['kind']=='external'}
  faults=[k+'.'+v for k,v in x.items()if k not in ext and v!=axes[k]['values'][0]]
  sig={k:''.join(v for v,m in masks[k].items() if m>>ix&1) for k in order}
  tracks=[({}, {},[],[])]
  for k in order:
   p=ports[k];new=[]
   for y,trace,missing,bad in tracks:
    pattern=[y[s]for w,s,n in p['inputs']];st=x.get(p['axis'],'*')
    valid=[r for r in p['rows']if active((r['state'],r['inputs']),st,pattern)]
    vals=sorted(set(v['out']for v in valid))
    conflict=len(vals)>1 and check[k]['mode']=='CHECK_OVERLAP'
    for v in vals or p['domain']:
     new.append(({**y,k:v},{**trace,k:[st,''.join(pattern),v,[z['id']for z in valid if z['out']==v]]},missing+([]if vals else[k]),bad+([k]if conflict else[])))
   tracks=new
  assert all(''.join(sorted(set(t[0][k]for t in tracks)))==sig[k]for k in order)
  z='CONFLICT'if any(l for _,_,_,l in tracks)else ('YES'if sig[out]==hit else 'NO')if len(sig[out])==1 else 'GAP'if any(b for _,_,b,_ in tracks)else 'BOTH'
  records.append(dict(kind='X',x=x,ext=ext,events=faults,ports=sig,traces=tracks,value=z))
  by[tuple(ext.items())].append(ix)
 n=len(records)
 for key,actual in by.items():
  for r in range(len(events)+1):
   for ev in it.combinations(events,r):
    js_=[i for i in actual if set(ev)<=set(records[i]['events'])]
    statuses={records[i]['value']for i in js_}
    no=next((i for i in js_ if records[i]['value']in ('NO','BOTH')),None)
    status='IMPOSSIBLE'if not js_ else 'NO'if no!=None else 'CONFLICT'if 'CONFLICT'in statuses else 'GAP'if 'GAP'in statuses else 'YES'
    records.append(dict(kind='J',events=ev,ext=dict(key),extensions=js_,counter=no,value=status))
 return records,n
def run(d,dest):
 cat=catalog(d);known=d.get('known',{});free=[i for i in cat if i not in known]
 choices=list(product({i:c['domain']if i in free else[known[i]]for i,c in cat.items()}))
 assert choices
 def make(f,loose=False):
  inp,check,needs=choose(d,f,cat,loose)
  g,U,m=build.compile_ports(inp)
  records,n=measure(g,U,m,check)
  return g,check,needs,records,n
 worlds=[];loose={};structures={}
 for j,f in enumerate(choices):
  loc=dest/str(j);loc.mkdir()
  g,check,needs,records,n=make(f)
  if any(r['value']=='CONFLICT'for r in records):
   g['nonpublishable']='inconsistent specifications: discard logic';g['cutsets']=False
   g['diagnostic_Q']=g['Q'];g['Q']=[]
  dump(loc/'model.json',g);dump(loc/'seal.json',dict(model=sha(js(g).encode()),condition=f))
  write(loc/'logic.md','Condition '+js(f)+'\n\n'+'\n\n'.join(build.describe(g))+'\n')
  dump(loc/'states.json',records);dump(loc/'rules.json',dict(audit=check,missing=needs))
  worlds.append(records)
  wire=js([[[k,list(v['inputs'])]for k,v in g['ports'].items()],{i:f[i]for i,r in cat.items()if 'cell'in r}])
  if wire not in structures:
   key=str(len(loose));structures[wire]=key
   _,al,ol=choose(d,f,cat,True)
   if any(v['mode']=='AMBIGUOUS' for v in al.values()):
    loose[key]=dict(ids=[j],rules=al,needs=ol,axes=g['axes'],results=['REFUSE' if a['value']!='IMPOSSIBLE'else 'IMPOSSIBLE'for a in records],ports=None)
    continue
   gl,al,ol,rl,_=make(f,True)
   loose[key]=dict(ids=[],rules=al,needs=ol,axes=gl['axes'],results=[r['value'] for r in rl],ports=[r['ports']for r in rl if r['kind']=='X'])
  loose[structures[wire]]['ids'].append(j)
 assert all([(t['ext'],t['events'])for t in w]==[(t['ext'],t['events'])for t in worlds[0]]for w in worlds)
 dump(dest/'type.json',loose)
 dump(dest/'before.json',dict(catalog=cat,designs=choices,known=known,length=n,conditions=[dict(if_design=f,model=str(j)+'/model.json')for j,f in enumerate(choices)]))
 initial=list(range(len(choices)))
 def answers(D,i):return sorted({worlds[j][i]['value']for j in D})
 def question(D,i,denied):
  for field in free:
   if field in denied:continue
   for j,l in it.combinations(D,2):
    a,b=worlds[j][i],worlds[l][i]
    if a['value']==b['value']or any(choices[j][u]!=choices[l][u]for u in free if u!=field):continue
    xi=i if i<n else next(k for k in a['extensions'] if worlds[j][k]['value']!=worlds[l][k]['value'])
    u,v=worlds[j][xi],worlds[l][xi]
    port=next((k for k in u['ports'] if u['ports'][k]!=v['ports'][k]),None)
    return field,dict(pair=[j,l],opposite=[a['value'],b['value']],x=xi,first=port,ports=[u['ports'],v['ports']],inputs=[row['traces'][0][1].get(port)for row in(u,v)])
 def ask(mode,i,F,D,key,pair):
  hint=copy.deepcopy(cat[key])
  if pair and pair['first']:
   o=pair['first'];hint['firstLocal']=dict(receiver=o,sources=d['nodes'][o]['links'],local=pair['inputs'])
  q=dict(mode=mode,index=i,prior=F.copy(),compatible=D,answers=answers(D,i)if i!=None else None,key=key,request=hint,witness=pair)
  send(q);a=json.loads(input());assert a['key']==key
  if a['value']!=None:
   assert a['value']in cat[key]['domain'];F[key]=a['value']
   D=[j for j in D if choices[j][key]==a['value']]
   assert D
  return D
 for mode in ['reset','batch','all']:
  result=[];cache={}
  seen=set();D=initial;F=known.copy();denied=set()
  if mode=='all':
   for k in free:D=ask(mode,None,F,D,k,None)
  for i in range(len(worlds[0])):
   if mode=='reset':D=initial;F=known.copy();denied=set()
   start=D;steps=[]
   while mode!='all'and len(answers(D,i))>1:
    q=question(D,i,denied)
    if not q:break
    key,pair=q;D=ask(mode,i,F,D,key,pair)
    if key not in F:denied.add(key)
    steps.append(dict(key=key,compatible=D,after=answers(D,i)))
   A=answers(D,i)
   stop='disagreement'if len(A)>1 else 'missing rule'if A==['GAP']else 'conflict'if A==['CONFLICT']else 'no extension'if A==['IMPOSSIBLE']else 'invariant'
   result.append(dict(start=start,steps=steps,end=D,value=A[0]if len(A)==1 else 'OPEN',stop=stop))
   if mode!='reset':continue
   for step in steps:
    ids=tuple(step['compatible'])
    if ids not in seen:
     seen.add(ids)
     # Reapply rule selection after evidence, using the surviving conditions only.
     for j in ids:
      z,ck,_,rs,_=make(choices[j])
      assert rs==worlds[j]
      cache[str(j)]=dict(selected={k:v['used'] for k,v in ck.items()},Q=[t['when']for t in z['Q']])
  final=[answers(D,i)for i in range(len(result))]if mode!='reset'else None
  dump(dest/(mode+'.json'),dict(items=result,final=final,models=D if final else None,rederived=cache))
if __name__=='__main__':
 file=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]).resolve();dest.mkdir()
 lib=Path('prior/core/build.py').resolve()
 reads=[]
 def guard(e,a):
  if e!='open':return
  p=Path(a[0]).resolve()
  if not a[2]&3:
   if p not in [file,lib]:raise PermissionError(str(p))
   reads.append(p.name)
  elif dest not in p.parents:raise PermissionError(str(p))
 sys.addaudithook(guard)
 import types
 build=types.ModuleType('build')
 exec(compile(lib.read_bytes(),str(lib),'exec'),build.__dict__)
 raw=file.read_bytes();d=json.loads(raw);tr=locate(d)
 tr['boundOutputs']=[k for k in tr['upstream'] if k in d['ports'] and d['ports'][k]['owner']in tr['bearers'] and d['ports'][k]['quantity']==d['goal']['quantity'] and d['ports'][k]['direction']=='out']
 for sel in d.get('selectors',[]):
  if sel['control']in tr['choices']:
   tr['choices'][sel['control']]['allowed']=sel['alternatives']
 if not d.get('nodes'):
  tr.update(status='UNRESOLVED',logic=None,cutsets=None,empty=[dict(x={},status='GAP',need='核实实现分配及端口响应')])
 else:
  assert tr['service']and tr['boundOutputs'] and tr['receivers']
  assert any(d['ports'][e]['owner']==d['target'][0] for e in tr['receivers'])
 dump(dest/'trace.json',tr)
 if d.get('nodes'):run(d,dest)
 dump(dest/'access.json',dict(input=sha(raw),reads=reads,code='preloaded interpreter, own script, then audit hook'))
