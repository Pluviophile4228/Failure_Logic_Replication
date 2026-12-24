"""Separate views. No lookup by path or fault ID."""
from copy import deepcopy

def graph(goal,g):
 a=g['allocations']; service=a['functions'][goal['function']]
 nodes=g['architecture']['nodes']
 def walk(u,t,seen):
  if u==t:yield [];return
  for e in g['architecture']['connections']:
   if e['medium']=='pressure' and e['src']==u and e['dst'] not in seen:
    for tail in walk(e['dst'],t,seen+[e['dst']]):yield [e]+tail
 paths=[]
 for d in a['deliveries']:
  if d['service']!=service['delivery']:continue
  for v in a['availability']:
   if v['system']!=d['system'] or 'manual' not in v['demand']:continue
   for p in a['providers']:
    if p['subfunction']!=d['subfunction'] or p['mode']!=v['mode']:continue
    for o in a['operating_equipment']:
     if o['mode']!=p['mode']:continue
     for i in a['station_interfaces']:
      if i['station']!=o['station'] or i['medium']!=d['medium']:continue
      for t,n in nodes.items():
       if n.get('role')!=d['receiver_role'] or n.get('bank')!=i['bank']:continue
       for edges in walk(p['resource'],t,[p['resource']]):
        paths.append(dict(mode=v['mode'],source=p['resource'],receiver=t,edges=edges,allocation=[service,d,v,p,o,i]))
 assert paths and not g['knowledge']['rules'] and not g['architecture']['population']['groups']
 return dict(paths=paths,stop=['wheel scope','directional port transfer licence','applicable event rules','supply coverage','actual response','capacity'],system='UNKNOWN')

def align(view,p):
 # Only compare declared modes. Never identify the two releases by name.
 selected=[(v,src,dst,bank,why) for v,src,dst,bank,why in p['plans'] if any(t['mode']==v for t in view['paths'])]
 assert len(selected)==len(p['plans']) and set(p['modes'])=={t['mode'] for t in view['paths']}
 p['plans']=selected
 return dict(goal=p['goal'],service=p['service'],requires=view['stop'],scope='separate manual O interpretation',plan=selected)

def binding(m,data,c,trial):
 rule=c['selector'];n=data['architecture']['nodes'];cfg=c['scope']
 slots={}
 for mode in (rule['initial'],rule['affected']):
  items={(k['node'],k['inlet'],k['outlet'])for p in m['paths']if p['mode']==mode
         for k in p['proof']['internal']if n[k['node']]['type']==rule['type'] and n[k['node']]['scope']==rule['scope']}
  if len(items)!=1:return dict(stop='role '+mode)
  slots[mode]=list(items.pop())
 left,right=slots.values()
 asset=n[right[0]]['asset']
 if left[0]==right[0] or asset!=n[left[0]]['asset']:return dict(stop='composite identity')
 if cfg['window']!=rule['window'] or cfg['design']!=data['p5']['configuration'] or cfg['phase']!=m['goal']['phase']:return dict(stop='window/scope')
 if right[1:]!=rule['ports'] or right[0] not in {t['node'] for t in data['O']['internal']}:return dict(stop='port direction')
 if rule['quantity']!='through_supply' or rule['effect']!='deny_passage':return dict(stop='effect')
 impacted=[p['id'] for p in m['paths'] if any([k['node'],k['inlet'],k['outlet']]==right for k in p['proof']['internal'])]
 if not impacted or any(p['mode']!=rule['affected'] for p in m['paths'] if p['id'] in impacted):return dict(stop='scope')
 # project the two distinct supply cuts onto the common downstream junction
 overlay=data['O']; projected=overlay['physical_projection']
 pairs={k:projected[k] for p in m['paths'] for k in p['edges'] if k in projected}
 after={v[-1] for k,v in pairs.items() if overlay['links'][k]['endpoints'][0]==right[0]}
 source=overlay['storage_node']
 merge=after & {v[-1]for k,v in pairs.items()if overlay['links'][k]['endpoints'][0]==source}
 assert len(merge)==1 and all(right[0] not in p['nodes'] for p in m['paths'] if p['source']==source)
 assert not any(e['asset']==asset for e in m['events'].values())
 b=dict(asset=asset,ports=slots,projected=pairs,merge=sorted(merge),control='UNKNOWN',original_K2=False,impact=impacted)
 if not trial or rule['permission']!='SYNTHETIC_ONLY':
  return dict(**b,stop='no accepted failure or control licence for O')
 return dict(**b,id=asset+'.'+rule['event'],rule=rule,key=cfg,stop=None)

def extend(m,b):
 assert b['stop'] is None
 a=deepcopy(m);k=b['id'];a['events'][k]=b;a['order'].append(k)
 for p in a['paths']:
  if p['id'] in b['impact']:p['events'].append(k)
 return a

def tests(m,data,c):
 out={'original':binding(m,data,c,False),'trial':binding(m,data,c,True)}
 for name,value in [('ports',c['selector']['ports'][::-1]),('type','metering-valve'),('window','W2'),('permission',None),('affected',next(x for x in m['modes'] if x not in [c['selector']['initial'],c['selector']['affected']]))]:
  changed=deepcopy(c);changed['selector'][name]=value
  out[name]=binding(m,data,changed,True)
  assert out[name]['stop']
 out['restore']=binding(m,data,c,True)
 assert out['restore']==out['trial']
 return out
