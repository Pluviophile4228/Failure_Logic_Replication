"""Custodian. Working directory is the unpacked pack. The child never receives trial labels."""
from pathlib import Path
import json,hashlib,subprocess,sys,os
def h(q):return hashlib.sha256(q.read_bytes()).hexdigest()
def js(a):return json.dumps(a,ensure_ascii=False,separators=(',',':'))
def put(p,a):
 with p.open('xb')as f:f.write(js(a).encode())
def read(p):return json.loads(Path(p).read_bytes())
exe=[sys.executable,'-I','-B','-S','-X','utf8']
def job(dest,j,t):
 q=dest/j
 docket=read(t['secret'])
 with (dest/(j+'.err')).open('xb')as log,(dest/(j+'.requests')).open('xb')as ask:
  proc=subprocess.Popen(exe+['core/solve.py',t['public'],str(q)],stdin=-1,stdout=-1,stderr=log)
  with (dest/(j+'.tmp')).open('xb') as diary:
   for line in proc.stdout:
    # Keep the archived CRLF log format across platforms. Parse the original bytes.
    record=line[:-1]+b'\r\n' if line.endswith(b'\n') and not line.endswith(b'\r\n') else line
    ask.write(record);ask.flush();a=json.loads(line);k=a['key']
    resp=dict(key=k,**docket.get(k,dict(value=None,basis='无此答复')))
    diary.write((js(dict(question=a,answer=resp))+'\n').encode());diary.flush()
    proc.stdin.write((js(resp)+'\n').encode());proc.stdin.flush()
  proc.stdin.close();exit=proc.wait()
  if exit:raise RuntimeError(j,exit,(dest/(j+'.err')).read_text('utf8')[-700:])
 (dest/(j+'.tmp')).rename(q/'exchange.jsonl')
 put(q/'frozen.json',{p.relative_to(q).as_posix():h(p)for p in sorted(q.rglob('*'))if p.is_file()})
if __name__=='__main__':
 dest=Path(sys.argv[1]);dest.mkdir(exist_ok=True,parents=True)
 for f in sys.argv[2:]:
  for j,t in read(f).items():job(dest,j,t)
  print('sealed',f,flush=True)
