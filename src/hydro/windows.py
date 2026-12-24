"""Local existential projection of v3 controlled alternatives.
1 means that no supporting profile exists for that port and use, not the actual port value.
Manual request, actuation, qualification, time and charge are optional completions.
"""
from pathlib import Path
import sys
P=Path(__file__).resolve().parents[2]/'models/hydro'
sys.path.insert(0,str(Path(__file__).resolve().parent))
from adapt import save,get,generate,read

def window(policy):
 d=generate();N=d['nodes'];T=d['types'];rules=read(P/'window/rules.json')
 old=get('architecture');design=read(P/'inputs/architecture.json')
 press=lambda a:{k['id']:(k['src'],k['dst']) for k in a['connections'] if k['medium']=='pressure'}
 assert press(old).items()<=press(design).items()
 for obj in old['nodes']:
  if obj+'.blocked'in N:assert old['nodes'][obj]['asset']==design['nodes'][obj]['asset']
 sc=rules['selector'];assert sc['permission']=='SYNTHETIC_ONLY'
 alg={r[0]:r for r in rules['responses']}
 assert alg[policy][1]==(['reserve_ready'] if policy=='I' else ['reserve_ready','ready'])
 # Select producer ports by actual inlet and upstream type, not by a set of affected wheels.
 providers={v['mode']:v['resource']for v in get('allocations')['providers']if v['subfunction']=='supply_brake_pistons'}
 affected=providers[sc['affected']]
 reserveSource=providers['EMERGENCY']+'.blocked'
 selected,=[key for key,v in old['nodes'].items()if v['type']==sc['type'] and any(f['src']==affected and f['dst']==key for f in old['connections'])]
 other,=[key for key,v in old['nodes'].items()if v['type']==sc['type'] and key!=selected and v['asset']==old['nodes'][selected]['asset']]
 axis=old['nodes'][selected]['asset']
 event=sc['event']
 d['axes'][axis]=dict(values=['ok',event],kind='fault',source='v3 selector SYNTHETIC_ONLY Q395/Q397/Q398/Q402')
 name=axis+'.cannot_open'
 T['gate']=dict(inputs=[],rows=[['ok',[],'0'],[event,[],'1']],source='v3 R-man R-reqM R-move R-port R-ready. Can timely opening be completed? not actual opening.')
 N[name]={'type':'gate','axis':axis,'in':{}}
 T['permit']=dict(inputs=['in0','denied'],rows=[['*',['1','*'],'1'],['*',['0','1'],'1'],['*',['0','0'],'0']],source='R-alt. If no E2 event, high pressure admissible; timely opening required.')
 ch=N[selected+'.blocked'];ch['type']='permit';ch['in']['denied']=['control_'+selected,name]
 require={'outlet':['R-out',reserveSource],'normal_lost':['R-arm:normal',other+'.blocked']}
 if policy=='D':require['denied']=['D:control',name]
 rows=[['*',['1','*'],'1'],['*',['0','0'],'1'],['*',['0','1'],'0']] if policy=='I' else [['*',['1','*','*'],'1'],['*',['0','0','*'],'1'],['*',['0','1','1'],'1'],['*',['0','1','0'],'0']]
 release='inventory.cannot_release'
 T['release']=dict(inputs=list(require),rows=rows,source='R-inv R-out R-arm '+policy+' '+alg[policy][3]+'; prior charge, retention, rated demand and timely EBU transfer admitted in a single low-HYD2 completion.')
 N[release]={'type':'release','axis':None,'in':require}
 for key,block in N.items():
  if block['type']=='K2_2':
   for src in block['in'].values():
    if src[1]==reserveSource:src[1]=release
 d['goal']='1.1.TL guaranteed in W / '+policy
 d['context']+=' v3 P5-O/1 premises including positive wet-runway baseline and no retained pressure or clamp. Single-mode admissible completions. No side capacity bound. A block excludes positive delivery for that purpose. Synthetic selector jam only.'
 d['source']+='; v3 engine/respond.py candidate + project.run; input/rules.json '+policy
 return d
if __name__=='__main__':
 for policy in ['I','D']:save(window(policy),Path(sys.argv[1])/('hydro_time'+policy+'.json'))
