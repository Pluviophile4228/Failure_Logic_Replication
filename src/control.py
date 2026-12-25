"""Post-generation crosswalk. Read a supplied G result tree and the separate N records.

Usage: python -I -B -S -X utf8 src/control.py RESULT_ROOT NEW_DIRECTORY
Accept six alias models or the full twelve control models. No model generation here.
"""
import csv, gzip, io, json, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT/'data/control'
FIG = ROOT/'figures/control'
WIRING = ('original', 'rewired', 'restored')
TARGET = {'FC1':'S.Mislead', 'FC2':'S.Loss'}
STATUS = {'?':'UNRESOLVED','0':'INSUFFICIENT','1':'SUFFICIENT','-':'INFEASIBLE'}

def encode(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(',',':'))

def get(path):
    return json.loads(path.read_bytes())

def rows(path):
    opener = gzip.open if path.suffix=='.gz' else open
    with opener(path,'rt',encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)

def table(path,header,values):
    buf = io.StringIO(newline='')
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow(header)
    writer.writerows(values)
    data = buf.getvalue().encode()
    with path.open('xb') as f:
        f.write(gzip.compress(data,mtime=0) if path.suffix=='.gz' else data)

def require(ok,*context):
    if not ok:
        raise ValueError(encode(context))

def index(pairs, tag):
    out = {}
    for key,item in pairs:
        require(key not in out,tag,'duplicate',key)
        out[key] = item
    return out

def aligned(a,b,tag):
    left = a.keys()-b.keys()
    right = b.keys()-a.keys()
    require(not left and not right,tag,'different key sets',sorted(left)[:2],sorted(right)[:2])

def pack(events):
    return ' '.join(sorted(events))

def gstate(row,lookup):
    x = row['x']
    require(set(x)==set(lookup),'axis mismatch',sorted(x))
    return pack(lookup[k][v] for k,v in x.items() if v!='ok')

def gcandidate(row,lookup):
    parts = row['events'].split('|') if row['events'] else []
    return pack(lookup[k][v] for k,v in (p.split('.') for p in parts))

def extend(ports,links,mode):
    # Receiver-only interpretation. The raw C4 sender remains present.
    p = dict(ports)
    for dest,src in links.items():
        p[dest] = ports[src]
    if mode=='alias' and p['S.In2']=='no_data':
        p['S.In2']='data_ko'
    return p

def provenance_comparison(base,goal,wiring,sem,lookup,links):
    pair = wiring+'_'+sem
    stem = 'n_'+pair+'_'+goal
    folder = base/stem
    m = get(folder/'model.json')
    require(m['goal']==goal and m['target']==[TARGET[goal],'1'],stem,'target coding')
    require({k:seq[0][0] for k,seq in m['wires'].items() if len(seq)==1}==links,stem,'links')
    require(set(m['axes'])==set(lookup),stem,'device universe')
    for k,v in lookup.items():
        require(set(m['axes'][k]['values'])==set(v)|{'ok'},stem,'modes',k)
    with gzip.open(folder/'states.jsonl.gz','rt',encoding='utf8') as f:
        x = index(((gstate(a,lookup),a) for a in map(json.loads,f)),stem+' G X')
    nx = index(((pack(a['X'].split()),a) for a in rows(REF/(pair+'.csv.gz'))),stem+' N X')
    aligned(x,nx,stem+' X')
    j = index(((gcandidate(a,lookup),(a['status'],a['minimal'],a['count']))
               for a in rows(folder/'candidates.csv.gz')),stem+' G J')
    nj = index(((pack(a['J'].split()),(STATUS[a[goal]],a['Min'+goal[-1]]))
                for a in rows(REF/(pair+'_J.csv.gz'))),stem+' N J')
    aligned(j,nj,stem+' J')
    require(len(x)==2**7*3**4 and len(j)==2**15,stem,'domain',len(x),len(j))
    keys = sorted(x)
    counts=Counter()
    for key in keys:
        a,b = x[key],nx[key]
        truth = b[goal]
        require(a['ref']==truth and a['ports'][TARGET[goal]]==truth,stem,'target',key,a['ref'],truth)
        require((a['Y'],a['N'],a['Q'])=={'1':(1,0,1),'0':(0,1,0),'?':(1,1,0)}[truth],
                stem,'outcome flags',key,a['Y'],a['N'],a['Q'])
        pred = {d+'.Out':b[d] for d in [*lookup,'V']}
        pred[TARGET[goal]]=truth
        p = extend(a['ports'],links,sem)
        require(a['ports']==pred and p['S.In2']==b['In2'],stem,'ports',key,p,pred,b['In2'])
        counts[truth]+=1
    cuts=set()
    status=Counter()
    for key,(v,minbit,num) in j.items():
        require((v,minbit)==nj[key],stem,'candidate',key,(v,minbit),nj[key])
        require((int(num)>0)==(key in x),stem,'compatibility',key,num)
        if minbit=='1':
            require(v=='SUFFICIENT',stem,'minimal but insufficient',key)
            cuts.add(key)
        status[v]+=1
    stats=dict(id=stem,interface=sem,goal=goal,states=len(x),hit=counts['1'],miss=counts['0'],
               unresolved=counts['?'],candidate_keys=len(j),infeasible=status['INFEASIBLE'],
               candidate_unresolved=status['UNRESOLVED'],sufficient=status['SUFFICIENT'],
               relations=len(m['Q']),minimal_sets=len(cuts))
    print(stem,len(x),len(j),'matched',flush=True)
    return x,j,cuts,stats

def posthoc(x,j,cuts,goal,out,links):
    # Exact hits in the original alias case are not positive sufficient terms.
    hit = [frozenset(k.split()) for k,a in x.items() if a['ref']=='1']
    minimal=[]
    for s in sorted(hit,key=lambda u:(len(u),sorted(u))):
        if not any(s>sub for sub in minimal):
            minimal.append(s)
    original = index(((pack(a['X'].split()),a) for a in rows(REF/'exact_min.csv')
                      if a['goal']==goal),goal+' N exact positives')
    aligned({pack(s):True for s in minimal},original,goal+' exact minima')
    visible=0
    report=[]
    for s in minimal:
        k=pack(s)
        old=original[k]
        require((j[k][0],j[k][1])==(STATUS[old['J_sufficient']],old['J_minimal']),goal,'posthoc',k)
        visible+=int(bool(old['visible_member_number']))
        more=after=''
        if goal=='FC1':
            require('P4' not in s,goal,'unexpected prior P4',k)
            more=pack(s|{'P4'})
            after=x[more]['ref']
            require(after=='0' and after==old['counterexample_goal'] and more==old['possible_counterexample_X'],goal,'P4 example',k)
        report.append([k,len(s),old['visible_member_number'],j[k][0],j[k][1],more,after])
    table(out/(goal+'_exact_minima.csv'),['events','order','visible_member_number','extension_status',
          'minimal_cut_set','with_P4','after_P4'],report)
    stats={'exact_orders':dict(Counter(len(s) for s in minimal)),'visible_members':visible}
    if goal=='FC2':
        require(cuts==set(original),goal,'exact vs sufficient minimal terms')
        checks=[]
        for key,row in sorted(x.items()):
            p=extend(row['ports'],links,'alias')
            a=p['V.Out']=='data_ko' and p['S.In2']=='data_ko'
            b=p['P4.Out']=='0' or 'F4' in key.split()
            require((row['ref']=='1')==a and (p['S.In2']=='data_ko')==b and
                    (p['C4.Out']=='no_data')==b,goal,'N-21/N-22',key)
            checks.append([key,row['ref'],p['V.Out'],p['S.In2'],p['C4.Out'],p['P4.Out'],int('F4' in key.split()),int(a),int(b)])
        table(out/'reference_gates.csv.gz',['events','FC2','vote','backup_received','backup_raw','supply_4',
                                          'F4','N21_rhs','N22_rhs'],checks)
        stats['N21_N22_pairs']=len(checks)
    return stats

def samples(x,links,goal,mode):
    checked=Counter()
    for a in rows(REF/'sample_fields.csv'):
        if a['mode']!=mode or a['field'] in set(TARGET.values())-{TARGET[goal]}:
            continue
        key = pack(a['events'].split())
        p=extend(x[key]['ports'],links,mode)
        val=p[a['field']]
        status='same' if val==a['reference'] else 'unresolved' if val=='?' else 'different'
        require((val,status)==(a['computed'],a['result']),mode,goal,'sample',key,a['field'])
        checked[status]+=1
    return dict(checked)

def observed(a):
    p = a['ports']
    local=(a['x']['C3']=='ok' and p['P3.Out']=='0' and
           p['C3.Out']=='no_data' and p['V.Out']=='data_ko')
    require(a['ref'] in {'0','1'},'incomplete alias',a['x'])
    return a['Y'],int(local),int(a['Y'] and local)

def differences(old,new,goal,wires,ds,examples):
    aligned(old,new,goal+' rewire')
    freq=Counter()
    for k in sorted(old):
        a,b=old[k],new[k]
        require(a['x']==b['x'],goal,'rewiring key',k)
        y,p,c=observed(a)
        z,q,d=observed(b)
        kind=''
        if y!=z:
            kind='outcome'
            freq['outcome_'+str(y)+str(z)]+=1
        elif y and z and c!=d:
            kind='process_only'
            freq['process_only_'+str(c)+str(d)]+=1
        require(bool(kind)==((y,c)!=(z,d)),goal,'joint delta',k)
        if not kind:
            continue
        pa=extend(a['ports'],wires['original'],'alias')
        pb=extend(b['ports'],wires['rewired'],'alias')
        ds.append([goal,k,encode(a['x']),kind,y,z,p,q,c,d,encode(pa),encode(pb)])
        freq[kind]+=1
        freq['joint']+=1
        if goal=='FC2' and k in ('E2 P4','E2 F1 P4'):
            for field in sorted(pa):
                examples.append([k,kind,field,pa[field],pb[field],int(pa[field]!=pb[field]),y,z,c,d])
    return dict(freq)

def main(result,out):
    nodes=list(rows(FIG/'figure13_nodes.csv'))
    lookup=index(((a['id'],json.loads(a['event_map'])) for a in nodes),'node')
    lookup={k:v for k,v in lookup.items() if v}
    links={w:index(((a['receiver'],a['source' if w=='original' else w+'_source'])
             for a in rows(FIG/'figure13_edges.csv')),w+' receiver') for w in WIRING}
    require(len(nodes)==len(links['original'])==13 and links['original']==links['restored'],'node/edge domain')
    require({k for k,v in links['original'].items()if links['rewired'][k]!=v}=={'P3.In'},'wire edit')
    modes=['alias']
    if any(result.glob('n_*_open_*')):
        modes.append('open')
    report={'interfaces':modes,'N_reference':'archived keyed comparison','model_counts':[],
            'original_alias':{},'wiring_changes':{},'sample_check':{},'restored':[]}
    changes=[];examples=[];t12=[]
    for mode in modes:
        for goal in TARGET:
            series={}
            for wiring in WIRING:
                x,j,cuts,stats=provenance_comparison(result,goal,wiring,mode,lookup,links[wiring])
                series[wiring]=(x,j,cuts)
                report['model_counts'].append(stats)
                if wiring=='original':
                    t12.append(stats)
                    report['sample_check'][stats['id']]=samples(x,links[wiring],goal,mode)
                    if mode=='alias':
                        report['original_alias'][goal]=posthoc(x,j,cuts,goal,out,links[wiring])
                    elif goal=='FC1':
                        transitions=[]
                        for key,a in sorted(x.items()):
                            if a['ref']!='1':
                                continue
                            more=pack(key.split()+['P4'])
                            require('P4'not in key.split() and x[more]['ref']=='?',goal,'open add P4',key)
                            transitions.append([key,more,a['ref'],x[more]['ref'],encode(a['ports']),encode(x[more]['ports'])])
                        table(out/'open_FC1_add_P4.csv',['events','plus_P4','FC1','FC1_plus_P4','ports','ports_plus_P4'],transitions)
                        report['open_FC1_add_P4']=len(transitions)
            old,new,back=[series[q]for q in WIRING]
            for i,record in enumerate(('states','candidates')):
                aligned(old[i],back[i],goal+' restoration')
                for k,a in old[i].items():
                    require(a==back[i][k],goal,mode,'restoration',record,k)
            require(old[2]==back[2],goal,mode,'restored sets')
            report['restored'].append(dict(goal=goal,mode=mode,states=len(back[0]),candidates=len(back[1]),cutsets=len(back[2])))
            if mode=='alias':
                report['wiring_changes'][goal]=differences(old[0],new[0],goal,links,changes,examples)
                if goal=='FC2':
                    a,b=old[2],new[2]
                    counts=report['FC2_cutsets']={'original':len(a),'rewired':len(b)}
                    for name,s in [('common',a&b),('added',b-a),('removed',a-b)]:
                        counts[name]=len(s)
                        table(out/('cutsets_'+name+'.csv'),['events','order','original','rewired','restored'],
                              [[k,len(k.split()),int(k in a),int(k in b),int(k in back[2])]for k in sorted(s)])
            del series,old,new,back,x,j,cuts
    require({a[0] for a in examples}=={'E2 P4','E2 F1 P4'},'example keys')
    table(out/'port_examples.csv',['events','change','port','original','rewired','changed',
          'FC2_old','FC2_new','process_old','process_new'],examples)
    table(out/'state_differences.csv.gz',['goal','events','state','change','y_old','y_new','P_old','P_new',
          'chi_old','chi_new','ports_old','ports_new'],changes)
    header=list(t12[0])
    table(out/'table12.csv',header,[[t[k]for k in header]for t in sorted(t12,key=lambda row:(row['interface']=='alias',row['goal']))])
    table(out/'figure15.csv',['goal','outcome_01','outcome_10','process_only_01','process_only_10',
          'outcome','process_only','joint'],[[goal]+[v[k]for k in ['outcome_01','outcome_10','process_only_01','process_only_10','outcome','process_only','joint']]
          for goal,v in report['wiring_changes'].items()])
    report['state_keys_checked']=sum(a['states'] for a in report['model_counts'])
    report['candidate_keys_checked']=sum(a['candidate_keys'] for a in report['model_counts'])
    report['differences']=0
    return report

if __name__=='__main__':
    result,out=map(Path,sys.argv[1:])
    out.mkdir(parents=True,exist_ok=False)
    try:
        summary=main(result,out)
    except Exception as exc:
        (out/'first_difference.json').write_text(encode({'detail':str(exc)}),encoding='utf8')
        raise
    (out/'control_summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf8')
