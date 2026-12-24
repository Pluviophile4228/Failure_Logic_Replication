"""Only entry. The broker knows reply sources; the inference process never sees this file's records."""
from pathlib import Path
import sys,subprocess,hashlib,json,shutil
exe=[sys.executable,'-X','utf8','-I','-B','-S']
def sha(q):return hashlib.sha256(q.read_bytes()).hexdigest()
def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def read(p):return json.loads(Path(p).read_bytes())
def save(p,x):
 with p.open('xb')as fp:fp.write(js(x).encode())
def log(f,x):
 f.write((js(x)+'\n').encode());f.flush()
def code():
 return {q.name:sha(q)for q in map(Path,['worker.py','logic.py','baseline_ho.py','joint.py'])}
def mkdir(dest):
 for child in ['models','traces']:(dest/child).mkdir(parents=True)
def transact(case,dest):
 plan=read('private/'+case+'.json')
 stage='pilot'if case=='pilot'else 'live'
 prefix=plan['model']
 def send(v):log(c.stdin,v)
 def get():
  line=c.stdout.readline()
  if not line:raise RuntimeError(case,c.wait(),err.read_bytes()[-700:])
  return json.loads(line)
 name=dest/'traces';err=name/(prefix+'.err')
 with err.open('xb')as e,(name/(prefix+'.events')).open('xb')as calls,(name/(prefix+'.answers')).open('xb')as sessions:
  c=subprocess.Popen(exe+['worker.py','public/'+prefix+'.json','requests/'+plan['request']+'.json',str(dest),stage],stdin=-1,stdout=-1,stderr=e)
  tick=get()['ready'];assert tick==sha(dest/'models'/(prefix+'.initial.json'))
  state={}
  for i,spec in enumerate(plan['calls']):
   ident=hashlib.sha256((case+str(i)).encode()).hexdigest()[:12]
   src=spec['private']
   send(dict(chain=ident,**{k:v for k,v in spec.items()if k!='private'}))
   while True:
    r=get()
    if 'done'in r:break
    if 'request'in r:
     q=r['request'];log(calls,r)
     k=q['key'];s=q['source']
     reply=dict(key=k,source=s,value=src[s][k],basis='controlled reply'if src[s][k]!=None else 'unavailable')
     log(calls,dict(receipt=reply));send(reply)
    else:
     a=r['session'];state[a['chain']]=src;log(sessions,a)
  send(None);c.stdin.close();assert c.wait()==0
 save(name/(prefix+'.broker.json'),state)
def pilot(dest):
 mkdir(dest);transact('pilot',dest)
 rows=[json.loads(s)for s in next((dest/'traces').glob('*.answers')).read_bytes().splitlines()]
 # Acceptance check isolated in the broker; no values passed back to child.
 tested=[];book=read(next((dest/'traces').glob('*.broker.json')))
 for s in rows:
  h='table.CTRL|ok|*0';r=book[s['chain']][s['source']][h]
  names=s['names'];got=s['result']['joint'];want={'1'}if len(names)==1 else {'1'+str(1-v if names[1]=='chi'else v)for v in ([0,1]if r is None else[r])}
  assert sorted(want)==got and all(step['key']==h for step in s['steps']),s
  if len(names)==1:assert not s['steps']
  if s['mode']=='pilot'and len(names)>1 and s['id'].endswith('.0'):assert len(s['steps'])==1
  tested.append(dict(id=s['id'],observe=names,asked=len(s['steps']),got=got,expected=sorted(want)))
 save(dest/'pilot-check.json',tested)
def seal(dest,filename):
 files={p.relative_to(dest).as_posix():sha(p)for p in sorted(dest.rglob('*'))if p.is_file()}
 save(dest/filename,dict(code=code(),files=files))
def verify(dest,f):
 m=read(dest/f);assert code()==m['code']
 for k,v in m['files'].items():assert sha(dest/k)==v,k
def stage(dest,part):
 if part=='pilot':
  dest.mkdir(parents=True)
  subprocess.run(exe+['old_probe.py',str(dest/'baseline.json')],check=True)
  pilot(dest/'pilot')
  seal(dest,'pilot.seal');return
 if part=='s18':
  verify(dest,'pilot.seal');mkdir(dest)
  for case in ['uFull','uGap','lGap','lFull']:transact(case,dest)
  seal(dest,'s18.seal');return
 if part=='gear':
  verify(dest,'s18.seal')
  transact('gGap',dest)
  book={}
  with (dest/'traces/sessions.jsonl').open('xb')as fp:
   for d in [dest/'pilot/traces',dest/'traces']:
    for q in sorted(d.glob('*.answers')):
     fp.write(q.read_bytes());book.update(read(q.with_suffix('.broker.json')))
  save(dest/'broker.json',book);seal(dest,'final.seal');return
 raise ValueError(part)
if __name__=='__main__':
 for s in sys.argv[2:]or ['pilot','s18','gear']:
  stage(Path(sys.argv[1]),s);print(s,'sealed',flush=True)
