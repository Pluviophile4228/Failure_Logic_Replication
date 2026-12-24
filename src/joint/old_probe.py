"""Only the published one-state projection. No modifications to baseline_ho."""
import json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from baseline_ho import System,answer,read
def probe():
 data=read('public/71448de55dce.json')
 x=read('requests/state.json')
 g=System(data);D=g.d
 y=g.backward(g.root,{})
 # Local observation at this single equipment setting, not a saved answer.
 chi=D.mul(y,D.atom('Actuation','Untimely_Braking'),g.backward('HPS',{}),g.backward('Actuation',{}),D.neg(g.backward('CTRL',{})))
 calls=[]
 for v in [0,1,None]:
  for V in [(y,),(y,chi)]:
   log=[]
   def get(k):
    log.append(k);return v
   value=answer(g,V,x,get)
   calls.append(dict(components=len(V),reply=v,asked=log,actual=value))
 return dict(sha256=hashlib.sha256(Path('baseline_ho.py').read_bytes()).hexdigest(),x=x,results=calls)
if __name__=='__main__':
 with Path(sys.argv[1]).open('x',encoding='utf-8',newline='\r\n')as f:json.dump(probe(),f,indent=1)
