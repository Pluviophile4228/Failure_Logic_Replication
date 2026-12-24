"""Keyed recount of G. No solver imports. The immutable state tables can also be audited alone."""
from pathlib import Path
import sys,io,json,csv,gzip,math,hashlib
from collections import Counter,defaultdict
P=Path(__file__).resolve().parents[1]
def read(q):return json.loads(q.read_bytes())
def compact(z):return json.dumps(z,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def stream(q):return (gzip.open if q.suffix=='.gz' else open)(q,'rt',encoding='utf-8-sig',newline='')
def sheet(q):
 with stream(q) as f:yield from csv.DictReader(f)
def states(q):
 if not q.exists():q=q.with_suffix('.jsonl.gz')
 with stream(q) as f:
  for line in f:yield json.loads(line)
def emit(q,cols,rows):
 with q.open('x',encoding='utf8',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(cols.split());w.writerows(rows)
def ident(x):return tuple(sorted(x.items()))
def indexed(rows):
 ans={}
 for v in rows:
  k=ident(v['x']);assert k not in ans,('duplicate',k);ans[k]=v
 return ans
def first(m):return (m&-m).bit_length()-1
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def main(base,out):
 out.mkdir(parents=True)
 index=list(sheet(P/'models/index.csv'));names={x['model_id']for x in index}
 assert len(index)==len(names)==32 and names=={q.stem for q in (P/'models/G').glob('*.json')}
 original={r['model_id']:r for r in sheet(P/'expected/models.csv')}
 drop={(x['model_id'],x['branch'],x['literal']):x for x in sheet(P/'expected/relaxations.csv')}
 assert len(original)==len(list(sheet(P/'expected/models.csv')))==len(index)
 assert len(drop)==len(list(sheet(P/'expected/relaxations.csv')))
 hist=iter(sheet(P/'expected/rows.csv.gz'))
 early={k:indexed(states(base/k/'states.jsonl.gz')) for k in ['x_first','x_auto']}
 evidence=[];deleted=[];literals=[];overview=[];tot=defaultdict(Counter); flags=[];target_keys=0
 for record in sorted(index,key=lambda v:v['model_id']):
  m=record['model_id'];folder=base/m
  assert record['input_file']==f'models/G/{m}.json' and record['model_file']==f'data/G/{m}/model.json'
  stored=P/record['model_file']
  assert digest(stored)==record['model_sha256']
  assert digest(folder/'model.json')==read(folder/'seal.json')['model']
  assert read(folder/'model.json')==read(stored)
  assert digest(P/record['input_file'])==record['input_sha256']
  M=read(folder/'model.json');target,hit=M['target']
  assert [target,hit]==[record['target_port'],record['target_value']]
  assert M['axes']==read(P/record['input_file'])['axes']
  ref=indexed(states(P/'expected/ports'/(m+'.jsonl')))
  assert len(ref)==math.prod(len(a['values']) for a in M['axes'].values())
  rows=list(states(folder/'states.jsonl.gz'));lits=defaultdict(int)
  plus=minus=unknown=generated=0;n=ports=raw=0
  legacy={}
  for _ in range(len(ref)):
   item=next(hist);key=ident(json.loads(item['x']));assert item['model_id']==m and key not in legacy;legacy[key]=item
  for i,a in enumerate(rows):
   x=a['x'];key=ident(x);b=ref.pop(key);check=legacy.pop(key)
   assert set(x)==set(M['axes'])and all(v in M['axes'][k]['values']for k,v in x.items())
   assert [str(b['ref']),str(a['ref']),str(a['Q']),str(a['Y']),str(a['N']),'|'.join(a['gap'])]==[check[k]for k in ['reference','readout','Q','Y','N','gaps']],(m,key,'historical row')
   obs=a['ports'].copy();missing=[];ports+=len(b['ports'])
   for k,y in b['ports'].items():
    if k not in obs and m in ('x_manual','x_parameter')and k in ('IL.format1','IR.format1','EWD.auto1','EWD.auto2'):
     missing.append(k);obs[k]=early['x_first' if k.endswith('1') else 'x_auto'][key]['ports'][k]
    assert obs[k]==str(y),(m,key,k,obs[k],y)
   assert set(missing)==set(filter(None,check['added'].split('|')))
   if missing:
    raw+=1;flags.append([m,compact(x),compact({k:obs[k]for k in missing})])
   assert a['ref']==str(b['ref'])==obs[target],(m,key,'target')
   code=a['ref'];bit=1<<i
   if code=='?':
    assert a['Y']==a['N']==1;unknown|=bit
   elif code==hit:
    assert a['Y'] and not a['N'];plus|=bit
   else:
    assert a['N'] and not a['Y'];minus|=bit
   if a['Q']:generated|=bit
   for k,v in key:lits[k,v]|=bit
   n+=1
  assert not ref and not legacy and generated==plus,(m,'Q')
  full=(1<<n)-1
  def area(when,skip=None):
   mask=full
   for k,values in when.items():
    if k!=skip:mask&=sum(lits[k,t] for t in values)
   return mask
  union=overlap=0;regions=[]
  assert len({t['id'] for t in M['Q']})==len(M['Q'])
  for rule in M['Q']:
   mask=area(rule['when']);assert mask and not mask&~plus
   overlap|=mask&union;union|=mask;regions.append(mask)
  assert union==plus==generated and not union&unknown
  for rule,mask in zip(M['Q'],regions,strict=True):
   solo=mask&~overlap;assert solo
   rid=rule['id'];deleted.append([m,rid,compact(rule['when']),mask.bit_count(),(mask&overlap).bit_count(),solo.bit_count(),compact(rows[first(solo)]['x'])])
   for k in rule['when']:
    extra=area(rule['when'],k)&~mask;bad=extra&minus;gap=extra&unknown;assert bad or gap
    refrow=drop.pop((m,rid,k));got=[mask.bit_count(),solo.bit_count(),bad.bit_count(),gap.bit_count()]
    assert got==[int(refrow[u])for u in ('support','exclusive','negative','open')],(m,rid,k)
    literals.append([m,rid,k,bad.bit_count(),gap.bit_count(),'COUNTER' if bad else 'MISSING_ONLY',compact(rows[first(bad or gap)]['x'])])
  counts=Counter();mini=0;unique=set()
  if (folder/'candidates.csv.gz').exists():
   codes={k+'.'+v:lits[k,v]for k,a in M['axes'].items()if a['kind']=='fault'for v in a['values'][1:]}
   external={k for k,a in M['axes'].items()if a['kind']!='fault'}
   checked={}
   for c in sheet(folder/'candidates.csv.gz'):
    ck=(ident(json.loads(c['fixed'])),tuple(sorted(filter(None,c['events'].split('|')))))
    assert ck not in unique;unique.add(ck)
    assert (int(c['count'])==0)==(c['status']=='INFEASIBLE')
    fixed,events=ck
    assert set(dict(fixed))==external and len(events)==len(set(events))
    mask=full
    for atom in fixed:mask &= lits[atom]
    for event in events:mask &= codes[event]
    kind='INFEASIBLE' if not mask else 'INSUFFICIENT' if mask&minus else 'UNRESOLVED' if mask&unknown else 'SUFFICIENT'
    assert mask.bit_count()==int(c['count'])and kind==c['status'],(m,ck,kind)
    for field,v in [('witness',mask),('negative',mask&minus),('missing',mask&unknown)]:
     assert c[field]==(str(first(v)) if v else ''),(m,ck,field)
    checked[ck]=(kind,int(c['minimal']))
    if int(c['minimal']):assert c['status']=='SUFFICIENT'
    counts[c['status']]+=1;mini+=int(c['minimal'])
   assert len(checked)==(1<<len(codes))*math.prod(len(M['axes'][j]['values'])for j in external)
   for (fixed,events),(kind,flag)in checked.items():
    if kind=='SUFFICIENT':
     assert flag==int(all(checked[fixed,events[:i]+events[i+1:]][0]!='SUFFICIENT'for i in range(len(events))))
    else:assert not flag
   audit=read(folder/'audit.json')
   assert dict(counts)==audit['candidates'] and mini==len(audit['minimal'])
  metrics=dict(models=1,records=n,established=plus.bit_count(),opposite=minus.bit_count(),unresolved=unknown.bit_count(),relations=len(regions))
  assert all(int(record[k])==v for k,v in metrics.items()if k!='models')
  assert [n,ports,raw,0,0,*list(metrics.values())[2:]]==[int(original[m][k]) for k in 'records fields raw_flags post_flags target_errors hit miss open rules'.split()],m
  tot[record['system']].update(metrics);tot['Total'].update(metrics)
  overview.append([m,hit,*list(metrics.values())[1:],ports,raw,0,0,0,len(unique),counts['SUFFICIENT']if counts else '',mini if counts else ''])
  target_keys+=ports
 assert next(hist,None)is None and not drop
 emit(out/'branch_deletion.csv','model_id branch when support overlap lost witness',deleted)
 emit(out/'literal_relaxation.csv','model_id branch literal negative unresolved reason witness',literals)
 emit(out/'stage_supplement.csv','model_id state joined_fields',flags)
 emit(out/'per_model.csv','model_id hit records established opposite unresolved relations ports raw_flags final_flags false_positive missed candidate_rows sufficient minimal',overview)
 emit(out/'table13.csv','system models records established opposite unresolved relations',[[k,*[tot[k][n]for n in metrics]]for k in [x for x in tot if x!='Total']+['Total']])
 result=dict(tot['Total'],ports=target_keys,stage_flags=len(flags),deletions=len(deleted),relaxations=len(literals),counter=sum(v[5]=='COUNTER'for v in literals),open_only=sum(v[5]=='MISSING_ONLY'for v in literals))
 (out/'metrics.json').write_text(compact(result),encoding='utf8')
 print(compact(result))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
