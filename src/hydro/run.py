"""Tables 5 to 7 and Figures 7 and 8. Use a fresh destination directory."""
from pathlib import Path
from collections import Counter
from copy import deepcopy
import csv, gzip, json, sys, traceback

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DATA=ROOT/'data/hydro'
MODELS=ROOT/'models/hydro'
sys.path.insert(0,str(HERE))
GIDS={'W':'hydro_all','I':'hydro_timeI','D':'hydro_timeD'}
ROLES={'NORMAL':'normal','ALTERNATE':'alternate','EMERGENCY':'emergency'}
SYMBOLS={'h1.NO_SUPPLY':'H1','h2.NO_SUPPLY':'H2','acc.NO_SUPPLY':'Ac','sov.NO_FLOW':'S',
         'amv_L.NO_FLOW':'ML','amv_R.NO_FLOW':'MR','selector.STUCK_NORMAL':'Js'}
TREE={'H1':'H1','H2':'H2','Ac':'ACC','S':'OFF','ML':'ML','MR':'MR','Js':'FS'}
def read(p):
    return json.loads(p.read_bytes())
def save(p,x):
    with p.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(x,f,ensure_ascii=False,sort_keys=True,indent=1)
def table(p,columns,rows):
    with p.open('x',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(columns.split())
        w.writerows(rows)
def rows(p):
    with (gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def key_by(L,key):
    d={key(v):v for v in L}
    assert len(d)==len(L),'duplicate key'
    return d
def projection(z):
    # Strip translated prose while preserving complete hypotheses and branch identities.
    rec={k:z[k] for k in ('goal','function','service','coverage','paths','receivers','missing','unverified',
                           'coverage_checks','unresolved_candidates','shared_path_assets')}
    rec['event_bindings']={n:{k:b[k] for k in ('id','asset','rule')} for n,b in z['events'].items()}
    rec['subsets']=None if z['evaluated_subsets'] is None else [
        {k:v for k,v in x.items() if k!='state'} for x in z['evaluated_subsets']]
    rec['minima']=None if z['combinations'] is None else [x['faults'] for x in z['combinations']]
    return rec
def build(out):
    """Compute before reading any archived observations. No reference loaded here."""
    import coverage, layers, bind, semantics, project, adapt, windows
    d=coverage.load_data(MODELS/'inputs')
    b=deepcopy(d)
    b['allocations']['providers']=[p for p in b['allocations']['providers'] if p['mode']!='ALTERNATE']
    c=deepcopy(d)
    c['architecture']['connections']=[e for e in c['architecture']['connections'] if e['id']!='acc.out>amv.in']
    limited=deepcopy(d)
    del limited['coverage_evidence']['services']['apply_braking']
    records={k:projection(coverage.analyze(x,'1.1.TL')) for k,x in
             [('A',d),('B',b),('C',c),('without_scope_records',limited)]}
    records['E']=projection(coverage.analyze(d,'1.2.TL'))
    save(out/'target_rebuilt.json',records)
    # The historical window input reuses the same allocation and physical graph.
    # Its knowledge view selects K1 and K2. P5 and the window rules supply the other relations.
    v=deepcopy(d)
    v['knowledge']['rules']=[x for x in v['knowledge']['rules'] if x['id'] in ('K1','K2')]
    v.update({q.stem:read(q) for q in (MODELS/'window').glob('*.json') if q.name!='rules.json'})
    c=read(MODELS/'window/rules.json')
    m=layers.construct(v,layers.prepare(v))
    threshold=semantics.configure(v,m)
    assert bind.binding(m,v,c,False)['stop']
    trial=bind.binding(m,v,c,True)
    seven=bind.extend(m,trial)
    save(out/'selector_scope.json',trial)
    windows_by_id={}
    projected={}
    for tag,mid in GIDS.items():
        z=project.run(tag,c,m if tag=='W' else seven,v,threshold,c['scenarios'][tag])
        windows_by_id[tag]=z
        save(out/f'{tag}.json',z)
        projected[mid]=adapt.generate() if tag=='W' else windows.window(tag)
        save(out/(mid+'.json'),projected[mid])
    return records,windows_by_id,trial['impact'],projected
def physical(q):
    # Compare the executable model. Only descriptive source annotations vary by language.
    return dict(target=q['target'],nodes=q['nodes'],
        axes=[(k,a['values'],a['kind']) for k,a in q['axes'].items()],
        types={k:(a['inputs'],a['rows']) for k,a in q['types'].items()})
def path_key(p):
    return (p['mode'],p['wheel'],p['receiver'],tuple(p['connections']))
def bindings(out,original,impact,archived):
    cases=[]
    for key,z in original.items():
        ref=archived[key]
        by=key_by(z['paths'],path_key)
        assert by==key_by(ref['paths'],path_key),('path',key)
        for name in z:
            if name!='paths': assert z[name]==ref[name],(key,name)
        if key=='E':
            assert z['coverage']=='UNVERIFIED' and z['minima'] is None
            continue
        counts=Counter(x['mode'] for x in z['paths'])
        cases.append([key,*[counts[k] for k in ROLES],len({(p['wheel'],p['receiver']) for p in z['paths']}),
                      z['coverage'],'NOT_GENERATED' if z['minima'] is None else 'GENERATED',
                      ' | '.join(v['need'] for v in z['missing']+z['unverified'])])
    table(out/'table05.csv','case normal alternate emergency unique_inlets scope combinations explanation',cases)
    info=[]
    all_paths=original['A']['paths']
    for p in all_paths:
        path_id='R%03d'%int(p['path_id'].split('-')[1])
        extra=['selector.STUCK_NORMAL'] if path_id in impact else []
        info.append([path_id,p['path_id'],p['side'],p['wheel'],p['receiver'],p['mode'],p['nodes'][0],
                     '|'.join(p['nodes']),'|'.join(p['assets']),'|'.join(p['connections']),
                     '|'.join(x for x in p['assets'] if x in ('sov','selector','amv_L','amv_R')),
                     '|'.join(p['events']),'|'.join(extra),' '.join(p['basis'])])
    table(out/'fig07_paths.csv','route target_path side wheel inlet mode source ordered_nodes ordered_assets ordered_links shared_valves static_events synthetic_direct_event source_keys',info)
    bound=key_by(read(DATA/'direct_bindings.json'),lambda a:a['id'])
    assert len(all_paths)==len(bound)
    for path in all_paths:
        name='R%03d'%int(path['path_id'].split('-')[1])
        candidate=bound[name]
        assert all(candidate[n]==path[n] for n in ('mode','wheel','receiver','nodes','assets'))
        assert candidate['edges']==path['connections'] and candidate['source']==path['nodes'][0]
        assert candidate['events']==path['events']+(['selector.STUCK_NORMAL'] if name in impact else [])
    events=[]
    for k,s in SYMBOLS.items():
        if s=='Js':
            touched=impact
            why='Synthetic only. The direct cut is the alternate passage. D also requires timely opening for release.'
            rule='selector'
        else:
            touched=['R%03d'%int(p['path_id'].split('-')[1]) for p in all_paths if k in p['events']]
            why='Conditional common or side-specific binding on listed routes'
            rule=original['A']['event_bindings'][k]['rule']
        assert touched and sorted(touched)==sorted(n for n,b in bound.items() if k in b['events'])
        events.append([s,k,TREE[s],rule,len(touched),'|'.join(sorted(touched)),why])
    table(out/'table06.csv','symbol event gate_leaf rule route_count direct_routes scope',events)
    return cases
def gate_closure(gates,events):
    facts={TREE[SYMBOLS[k]] for k in events}
    used=[]
    while True:
        size=len(facts)
        for row in gates:
            op=row['operation']
            assert op in ('OR','AND','TRANSFER')
            fn=any if op=='OR' else all
            if row['output'] not in facts and fn(a in facts for a in row['inputs'].split('|')):
                facts.add(row['output'])
                used.append(row['gate'])
        if len(facts)==size:return 'Z' in facts,' '.join(used)
def keyed_file(p):
    with gzip.open(p,'rt',encoding='utf-8') as f:
        return [json.loads(line) for line in f]
def event_key(item):
    return frozenset(k+'.'+v for k,v in item['x'].items() if v!='ok')
def set_text(a):return '|'.join(k for k in SYMBOLS if k in a)
def bits_of(a,order):
    assert a<=set(order)
    return ''.join(str(int(ev in a)) for ev in order)

def review(mode,g,out):
    if mode=='reproduce':
        records,z,impact,compiled=build(out)
        for mid,f in compiled.items():
            assert physical(f)==physical(read(ROOT/'models/G'/(mid+'.json'))),('gate conversion',mid)
    else:
        assert mode=='verify'
        records=read(DATA/'target_archive.json')
        z={k:read(DATA/(k+'.json')) for k in GIDS}
        impact=read(DATA/'archive_impact.json')
    scopes=bindings(out,records,impact,read(DATA/'target_archive.json'))
    assert impact==read(DATA/'archive_impact.json')
    gates=rows(DATA/'tree_gates.csv')
    archive=key_by(rows(DATA/'tree_archive.csv'),lambda x:(x['policy'],x['J']))
    window=key_by(rows(DATA/'window_archive.csv'),lambda x:(x['policy'],x['X_or_J']))
    static=key_by(records['A']['subsets'],lambda x:frozenset(x['faults']))
    measures={};cuts={};minimal={};tree=[];fig8=[];cut_rows=[];policies=[];propagation=[]
    for tag,mid in GIDS.items():
        old=read(DATA/(tag+'.json'))
        q=z[tag]
        for field,v in q.items():
            if field in ('exact','terms'):
                assert set(old[field])==set(v)
                for bits,item in v.items():
                    assert old[field][bits]==item,(mid,field,bits)
            else:
                assert v==old[field],(mid,field)
        origin=g/mid
        states=key_by(keyed_file(origin/'states.jsonl.gz'),event_key)
        cand=key_by(rows(origin/'candidates.csv.gz'),lambda x:frozenset(filter(None,x['events'].split('|'))))
        order=q['order']
        assert states.keys()==cand.keys() and len(states)==2**len(order)
        assert {bits_of(x,order) for x in states}==set(q['exact'])==set(q['terms'])
        actual={x:int(y['Y']) for x,y in states.items()}
        monotone=0;frag_mismatch=0
        for x,a in states.items():
            bits=bits_of(x,order)
            v=q['exact'][bits]
            j=q['terms'][bits]
            gate=archive.pop((tag,bits))
            assert set(gate['required'].split())==set(v['effective'])==x
            u=actual[x]
            assert u==a['Q']==(v['non_target'] is None)==int(gate['exact_guarantee']), (mid,bits,'exact')
            assert v['target'] and not a['gap']
            extensions=[y for y in states if x<=y]
            hit=all(actual[y] for y in extensions)
            is_min=hit and not any(actual[y] for y in states if y<x)
            assert len(extensions)==int(cand[x]['count'])>0
            assert hit==j['system']==(cand[x]['status']=='SUFFICIENT')==int(gate['cut'])
            assert is_min==j['minimal']==int(cand[x]['minimal'])
            assert not u or hit,(mid,bits,'monotonicity')
            monotone+=len(extensions)
            proof,used=gate_closure(gates,x)
            assert proof==int(gate['defensible_by_selected_gates']) and used==gate['gates']
            frag_mismatch+=int(proof!=hit)
            if tag=='W':
                assert hit==proof==('loss' in static[x])
                tree.append([bits,set_text(x),used,int(proof),u,int(proof!=u)])
                port=a['ports']
                # The explanatory process requires a healthy transmitting shutoff valve.
                # Derive it from the actual state and full path outputs.
                normal=sorted(k for k in port if k.startswith('brakeN_'))
                other=sorted(k for k in port if k.startswith('brakeA_'))
                assert len(normal)==len(other)==8
                upstream=int(port['h1.blocked'])
                stopped=int(a['x']['sov']=='NO_FLOW')
                assert int(port['sov.blocked'])==(upstream or stopped)==int(port['selN.blocked'])
                assert all(int(port[k])==int(port['selN.blocked']) for k in normal)
                both=all(int(port[k]) for k in normal+other)
                assert both==u
                R=upstream and all(int(port[k]) for k in other)
                process=R and not stopped
                assert not R or u
                fig8.append([bits,set_text(x),upstream,stopped,port['sov.blocked'],port['selN.blocked'],
                             ''.join(port[k] for k in normal),''.join(port[k] for k in other),u,int(R),int(process)])
            else:
                wb=window.pop((tag,bits))
                counter=v['non_target'] or {}
                pr=counter.get('profile',{})
                assert int(wb['has_target'])==1 and int(wb['extensions'])==len(extensions)
                assert int(wb['cut'])==hit and int(wb['minimal'])==is_min
                assert (wb['non_target_rho'],wb['non_target_mode'],wb['non_target_route'])==(
                    counter.get('rho',''),pr.get('mode',''),pr.get('route',''))
                assert wb['counter_X']==(j['non_target'] or '')
                propagation.append([tag,bits,set_text(x),int(bool(v['target'])),int(bool(counter)),u,
                                    int(proof),int(proof!=u),pr.get('route',''),counter.get('rho','')])
        cuts[tag]={x for x,y in actual.items() if y}
        minimal[tag]={x for x in cuts[tag] if not any(y<x for y in cuts[tag])}
        assert {bits_of(x,order) for x in cuts[tag]}==set(q['sets']['F'])
        assert {bits_of(x,order) for x in minimal[tag]}==set(q['sets']['M'])
        for x in sorted(minimal[tag],key=lambda a:bits_of(a,order)):
            cut_rows.append([tag,bits_of(x,order),set_text(x),len(x)])
        if tag!='W':
            policies.append([tag,len(states),len(cuts[tag]),len(minimal[tag]),
                             ' ; '.join(set_text(a) for a in sorted(minimal[tag],key=set_text) if 'selector.STUCK_NORMAL' in a)])
        measures[tag]=dict(model=mid,states=len(states),holds=sum(actual.values()),cuts=len(cuts[tag]),minima=len(minimal[tag]),
                           extension_pairs=monotone,gate_fragment_disagreement=frag_mismatch)
    assert not archive and not window
    assert minimal['W']==set(map(frozenset,records['A']['minima']))
    assert cuts['I']<=cuts['D']
    added=[]
    for x in sorted(cuts['D']-cuts['I'],key=set_text):
        bits=bits_of(x,z['I']['order'])
        i=z['I']['exact'][bits]['non_target']
        b=z['D']['exact'][bits_of(x,z['D']['order'])]
        assert i and not b['non_target']
        added.append([bits,set_text(x),i['profile']['mode'],i['profile']['route'],i['rho'],
                      b['profiles']['EMERGENCY/auto'],b['profiles']['EMERGENCY/manual']])
    tree.sort();fig8.sort();propagation.sort()
    tree_columns='bits events gates_fired tree_Z system_B different'
    table(out/'tree_W.csv',tree_columns,tree)
    table(out/'tree_W_differences.csv',tree_columns,[a for a in tree if a[-1]])
    table(out/'fig08_states.csv','bits events source_blocked shutoff_event shutoff_blocked selector_normal_blocked normal_L1_to_R4 secondary_L1_to_R4 B R chi',fig8)
    table(out/'minimal_sets.csv','scope bits events order',cut_rows)
    table(out/'table07.csv','policy feasible_candidates sufficient_candidates minimal_sets selector_minima',policies)
    table(out/'added_D.csv','bits events counter_mode_I counter_route_I residual_ratio_I emergency_auto_D emergency_manual_D',added)
    table(out/'time_check.csv','policy bits events target_possible non_target_possible guaranteed tree_fragment different counter_route residual_ratio',propagation)
    # Tables in this package are regression targets, never generation inputs.
    for file in ('table05.csv','table06.csv','table07.csv','fig07_paths.csv','fig08_states.csv',
                 'added_D.csv','tree_W.csv','minimal_sets.csv','tree_W_differences.csv','time_check.csv'):
        parent=ROOT/'tables' if file.startswith('table') else ROOT/'figures/hydro' if file.startswith('fig') else DATA
        assert rows(out/file)==rows(parent/file),('table',file)
    return dict(mode=mode,status='MATCH',table05=scopes,models=measures,
                common_minima=len(minimal['I'] & minimal['D']),added=len(added),
                figure8=dict(R=sum(r[-2] for r in fig8),chi=sum(r[-1] for r in fig8)),
                tree_Z_differences_W=sum(r[-1] for r in tree),
                inputs='target + window + G local-model checks' if mode=='reproduce' else 'archived keywise checks')

if __name__=='__main__':
    mode,g,out=sys.argv[1:]
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    try:
        result=review(mode,Path(g),out)
    except Exception as exc:
        table(out/'differences.csv','type key_or_reason',[[type(exc).__name__,repr(exc)]])
        save(out/'summary.json',dict(mode=mode,status='MISMATCH',first=repr(exc)))
        raise
    table(out/'differences.csv','type key_or_reason',[])
    save(out/'summary.json',result)
    print(json.dumps(result,sort_keys=True))
