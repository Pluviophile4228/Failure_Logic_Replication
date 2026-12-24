"""S18 typed ports. Output 1 means blocked, never pressure magnitude."""
from pathlib import Path
import sys,json,hashlib
P=Path(__file__).resolve().parents[2]/'models/hydro'
def read(f):return json.loads(f.read_bytes())
def get(k):return read(P/'inputs'/(k+'.json'))
def save(d,f):
 with f.open('x',encoding='utf8',newline='\n') as g:json.dump(d,g,ensure_ascii=False,indent=2)
def select(key):
 goal=get('sfha')[key];a=get('allocations');g=get('architecture')
 delivery=a['functions'][goal['function']]['delivery']
 proc,=[x for x in a['deliveries'] if x['service']==delivery]
 demand=get('assumptions')['pressure_demand'] if proc['medium']=='pressure' else 'automatic'
 modes={x['mode'] for x in a['availability'] if x['system']==proc['system'] and demand in x['demand']}
 providers=[x['resource']for x in a['providers'] if x['subfunction']==proc['subfunction'] and x['mode']in modes]
 stations={x['station']for x in a['operating_equipment']if x['mode']in modes}
 banks={x['bank']for x in a['station_interfaces']if x['station']in stations and x['medium']==proc['medium']}
 receivers={k:v['bank'] for k,v in g['nodes'].items()if v.get('role')==proc['receiver_role']and v['medium']==proc['medium']and v['bank']in banks}
 ev=get('coverage_evidence')['services'][delivery]
 return dict(key=key,delivery=delivery,providers=providers,receivers=receivers,medium=proc['medium'],coverage=ev,
             modes=sorted(modes),banks=sorted(banks),goal=goal)
def generate():
 sel=select('1.1.TL');a=get('architecture');k=get('knowledge')['rules']
 assert sel['coverage']['braked_wheels']==sum(map(len,a['population']['groups'].values()))
 assert sorted(sel['coverage']['terminal_banks'])==sorted(sel['receivers'].values())==sel['banks']
 assert sorted(sel['coverage']['modes'])==sel['modes']
 axes={};N={};T={};terminals=[]
 def typ(name,ports,rows,ref):
  v=dict(inputs=ports,rows=rows,source=ref)
  if name in T:assert T[name]==v
  T[name]=v;return name
 def put(name,ty,inputs,axis=None):
  item={'type':ty,'axis':axis,'in':inputs}
  if name in N:assert N[name]==item
  N[name]=item
 def port(node,side,wheel):
  obj=a['nodes'][node]
  suffix={'per-side':'_'+side,'per-wheel':'_'+wheel,'common':''}[obj['scope']]
  name=node+suffix+'.blocked'
  if name in N:return name
  edges=sorted([x for x in a['connections']if x['medium']==sel['medium']and x['dst']==node],key=lambda x:x['id'])
  links={'in'+str(i):[e['id']+suffix,port(e['src'],side,wheel)]for i,e in enumerate(edges)}
  rules=[rule for rule in k if obj['type'] in rule.get('types',[])and obj['scope']in rule['scopes']]
  assert len(rules)<=1
  assert edges or node in sel['providers']
  axis=None;n=len(edges);slots=list(links)
  if rules:
   rule,=rules;axis=obj['asset']+suffix;f=rule['event'];ref=rule['id']+' '+rule['source']+' Q397'
   axes[axis]=dict(values=['ok',f],kind='fault',source=ref)
   rows=[[f,['*']*n,'1']]
   if not edges:rows+=[['ok',[],'0']]
   else:
    rows+=[['ok',['1']*n,'1']]+[['ok',['1']*i+['0']+['*']*(n-i-1),'0'] for i in range(n)]
   ty=typ(rule['id']+'_'+str(n),slots,rows,ref+' K3 Parallel inputs allow any remaining source')
  else:
   assert n==1
   ty=typ('pass',slots,[['*',[x],x]for x in '01'],'K3 Q397 Pass the blockage flag only')
  put(name,ty,links,axis);return name
 def observe(name,ports):
  links={'left':['obsL_'+name,ports[0]],'right':['obsR_'+name,ports[1]]}
  put(name,typ('allBlocked',list(links),[['*',['0','*'],'0'],['*',['1','0'],'0'],['*',['1','1'],'1']],'K3 Q395 Q398 Q402 Both inputs blocked'),links)
  return name
 for side,wheels in a['population']['groups'].items():
  for wheel in wheels:
   terminals.append(observe(wheel+'.both',[port(t,side,wheel)for t in sel['receivers']]))
 ix=0
 while len(terminals)>1:
  ix+=1;terminals.append(observe('pair'+str(ix)+'.blocked',[terminals.pop(0),terminals.pop(0)]))
 return dict(goal='1.1.TL pressure prerequisite',context='Q.6-3 O Manual landing demand. Persistent events and conditional K1/K2 bindings. Blocked=1. Zero leaves supply possible. No omitted supplier or bypass.',source='S18 target inputs. Q395/Q397/Q398/Q402. Logical wheel positions only.',target=[terminals[0],'1'],allocation=json.dumps(sel,ensure_ascii=False),axes=axes,types=T,nodes=N)
if __name__=='__main__': save(generate(),Path(sys.argv[1]))
