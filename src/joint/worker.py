"""One public input, isolated responder. Symbolic reasoning before instantiating individual queries."""
import sys,json,hashlib,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from logic import Engine,possible,key,js,restrict,sample
def send(x):print(json.dumps(x,ensure_ascii=False,separators=(',',':')),flush=True)
def get():return json.loads(input())
def emit(q,x):
 data=json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()
 with q.open('xb')as f:f.write(data)
 return hashlib.sha256(data).hexdigest()
def resolve(e,trial,names,x,known,denied,seq):
 D=e.D;idx=e.snapshot(names,known);start=idx;steps=[];lim=restrict(D,x or {})
 while True:
  s=e.views[idx]
  if not D.mul(lim,s['differ']):stop='determined';break
  choices=[h for h in e.fields if h not in known and h not in denied and D.mul(lim,s['byKey'][h])]
  if not choices:stop='no_source';break
  choices.sort(reverse=trial['reverse']);h=choices[0]
  w=e.distinguish(s,h,x);ctx=e.contexts[h]
  prompt=dict(model=stem,id=seq,chain=trial['chain'],names=names,x=x,key=h,source=trial['source'],pre=idx,
     known=known.copy(),users=ctx['U'],row=ctx['references'],inputs={k:e.audit[k]['ports']for k in ctx['U']},witness=w)
  send(dict(request=prompt))
  a=get()
  assert (a['key'],a['source'])==(h,trial['source'])
  value=a['value'];assert value in (0,1,None)
  if value is None:denied.add(h)
  else:known[h]=value
  nxt=e.snapshot(names,known)
  if value is not None:
   assert all(D.at(s['roots'][k],h,value)==e.views[nxt]['roots'][k]for k in names)
  steps.append(dict(prompt,post=nxt,value=value,affected=ctx['U'],reply=a))
  idx=nxt
 result=possible(D,e.views[idx],x)if x else None
 return dict(model=stem,id=seq,chain=trial['chain'],mode=trial['mode'],source=trial['source'],x=x,names=names,start=start,end=idx,
    steps=steps,stop=stop,blocked=sorted(denied),result=result,reverse=trial['reverse'])
def job(model,request,dest,pilot):
 global stem
 stem=model.stem
 allowed=[model,request]+([Path('requests/state.json')]if pilot else [])
 opened=[]
 def audit(event,args):
  if event!='open':return
  path=Path(args[0]).resolve()
  if not args[2]&3:
   if path not in [q.resolve()for q in allowed]:raise PermissionError(str(path))
   opened.append(path.name)
  elif dest.resolve() not in path.parents:raise PermissionError(str(path))
 sys.addaudithook(audit)
 sources={}
 def read(q):
  a=q.read_bytes();sources[q.as_posix()]=hashlib.sha256(a).hexdigest();return json.loads(a)
 a,b=read(model),read(request);x0=read(allowed[-1])if pilot else None
 e=Engine(a,b);views=b['views']
 for names in views:e.snapshot(names,{})
 if not pilot:e.snapshot(list(e.outputs),{})
 pre=emit(dest/'models'/(stem+'.initial.json'),e.export())
 send(dict(ready=pre))
 inst=False;batchDone=None
 while True:
  trial=get()
  if not trial:break
  single=trial['mode']=='single'
  if single and not inst:
   # No paired table exists. The symbolic prefix and all shared sessions are sealed.
   batchDone=emit(dest/'models'/(stem+'.symbolic.json'),e.export());inst=True
  assert not inst or single
  if single:
   states=(dict(zip(e.g.x,t)) for t in itertools.product(*e.g.x.values()))
  else:states=[x0]
  for j,x in enumerate(states):
   known={};blocked={}
   for i,view in enumerate(trial['views']):
    names=list(e.outputs)if view=='all'else views[view]
    source=trial['sources'][i]
    cmd=dict(trial,source=source)
    if single:cmd['chain']+='-'+str(j)
    result=resolve(e,cmd,names,x,known,blocked.setdefault(source,set()),cmd['chain']+'.'+str(i))
    send(dict(session=result))
  send(dict(done=1))
 final=emit(dest/'models'/(stem+'.json'),e.export())
 emit(dest/'traces'/(stem+'.read.json'),dict(allowed=sources,reads=opened,initial=pre,shared=batchDone,final=final))
if __name__=='__main__':job(*map(Path,sys.argv[1:4]),sys.argv[4]=='pilot')
