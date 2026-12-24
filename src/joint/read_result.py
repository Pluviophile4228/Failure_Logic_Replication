"""Inspect a sealed session at a given state. No use of the inference engine."""
from pathlib import Path
import sys,json
gen=Path(sys.argv[1])
session=next(json.loads(s) for s in (gen/'traces/sessions.jsonl').read_bytes().splitlines() if json.loads(s)['id']==sys.argv[2])
prefix='pilot' if session['mode']=='pilot' else ''
model=json.loads((gen/prefix/'models'/(session['model']+'.json')).read_bytes())
x=json.loads(Path(sys.argv[3]).read_bytes()) if len(sys.argv)>3 else session['x']
if not x or set(x)!=set(model['inputs']) or any(x[k]not in model['domains'][k]for k in x):
 raise ValueError('supply a complete equipment-state JSON')
def evaluate(root):
 while root>1:
  i,children=model['nodes'][root]
  field=model['variables'][i]
  root=children[model['domains'][field].index(x[field])]
 return root
def show(sid):
 view=model['snapshots'][sid]
 outputs=[bits for bits,r in view['joint'].items()if evaluate(r)]
 certain={}
 for i,name in enumerate(view['names']):
  cert=[b for b,r in enumerate(view['sure'][name])if evaluate(r)]
  certain[name]=cert[0]if len(cert)==1 else None
  assert set(v[i] for v in outputs)==({str(cert[0])}if len(cert)==1 else {'0','1'})
 return dict(sid=sid,known=view['known'],names=view['names'],joint=sorted(outputs),certain=certain,
             relevant=[k for k,r in view['byKey'].items()if evaluate(r)],family=view['family'])
print(json.dumps(dict(x=x,start=show(session['start']),after=[show(r['post'])for r in session['steps']],
                       end=show(session['end']),sessionStop=session['stop']),ensure_ascii=False,indent=1))
