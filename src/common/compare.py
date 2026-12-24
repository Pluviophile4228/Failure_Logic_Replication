"""Join an independently produced reference by exact device states and compare its declared fields."""
from pathlib import Path
import json,gzip,csv,sys,hashlib
src,out,checks=map(Path,sys.argv[1:]);g=json.loads(src.read_bytes());goal=g['target'][0]
def load(path):
 p=path if path.exists()else Path(str(path)+'.gz')
 with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig')as f:
  for row in f:
   if row.strip():yield json.loads(row)
def key(r):return tuple(r['x'][k]for k in g['axes'])
ref={}
for r in load(checks/(out.name+'.jsonl')):
 k=key(r);assert k not in ref;ref[k]=r
def js(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def summary():return dict(rows=0,checked=0,ports=0,unmatched=0,different=0,first=None,unknown=0)
z=summary()
with (out/'check.csv').open('x',encoding='utf-8-sig',newline='')as f:
 w=csv.writer(f);w.writerow('case row assignment reference observed Q Y N missing first_port reference_at_port read_at_port checked_ports'.split())
 for i,m in enumerate(load(out/'states.jsonl.gz')):
  z['rows']+=1;r=ref.pop(key(m),None);p=None;a=b=''
  if r is None:z['unmatched']+=1
  else:
   z['checked']+=1;pp=r.get('ports',{});z['ports']+=len(pp)
   for k in list(g['order'])+[t for t in pp if t not in g['order']]:
    if k in pp and str(pp[k])!=m['ports'].get(k):
     p=k;a=pp[k];b=m['ports'].get(k);break
   if str(r['ref'])!=m['ref'] and not p:p=goal;a=r['ref'];b=m['ref']
   if p:
    z['different']+=1
    if not z['first']:z['first']=[i,p,r,m]
  z['unknown']+=int(m['ref']=='?')
  w.writerow([out.name,i,js(m['x']),r['ref']if r else '',m['ref'],m['Q'],m['Y'],m['N'],'|'.join(m['gap']),p,a,b,len(r.get('ports',{})) if r else 0])
z['unused']=len(ref)
(out/'check.json').write_bytes(js(z).encode())
