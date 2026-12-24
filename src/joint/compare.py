"""Post-seal audit only. Interpret emitted decision diagrams without generator imports.
The forward table indexes actual responses by (model, external/equipment axes,
design fields). No row number is a physical or logical identity.
"""
from pathlib import Path
from collections import Counter,defaultdict
import json,csv,sys,itertools,traceback

def read(p):
    return json.loads(p.read_bytes())

def token(d):
    return json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(',',':'))

def write(p,x):
    with p.open('x',encoding='utf8',newline='\n')as f:
        json.dump(x,f,ensure_ascii=False,indent=1,sort_keys=True)

def vector(values,names):
    return ''.join(str(int(values[name])) for name in names)

def consensus(words):
    return [int(col[0]) if len(set(col))==1 else None for col in zip(*words)]

def match(assigned,condition):
    return all(assigned.get(k)==v for k,v in condition.items())

def states(rows):
    indexed=defaultdict(dict)
    for row in rows:
        x,d=token(row['x']),token(row['d'])
        assert d not in indexed[x], (x,d)
        indexed[x][d]=row
    return {x:list(z.values()) for x,z in sorted(indexed.items())}

def spans(options,names):
    return {vector(v['obs'],names) for v in options}

def distinguish(options,names):
    keys=set()
    for a,b in itertools.combinations(options,2):
        changed=[k for k,v in a['d'].items()if b['d'][k]!=v]
        if len(changed)==1 and vector(a['obs'],names)!=vector(b['obs'],names):
            keys.add(changed[0])
    return keys

def down(options,names):
    return any(len({vector(z,names)for z in row['H'].values()})>1 for row in options)

class Interpreter:
    def __init__(self,m):
        self.m=m
        self.graph=m['nodes']
        self.names=m['variables']
        self.domains=m['domains']
        assert len(self.names)==len(set(self.names)) and set(self.names)==set(self.domains)
        self.table=[None,None]
        self.deps=[set(),set()]
        for i,sons in self.graph[2:]:
            name=self.names[i]
            assert len(sons)==len(self.domains[name]) and all(0<=s<len(self.table)for s in sons)
            self.table.append((name,dict(zip(self.domains[name],sons))))
            self.deps.append({name}.union(*(self.deps[s] for s in sons)))
    def bit(self,id_,bindings):
        while id_ not in (0,1):
            var,index=self.table[id_]
            id_=index[bindings[var]]
        return id_

scopes=(('phi',),('phi','chi'),('phi','p'))
class Audit:
    def __init__(self,generated,out):
        self.generated=generated
        self.out=out
        self.reasons=[]
        self.stats=Counter()
        self.modelstats={}
        self.steps={}
        self.mains={}
        self.details=[]
        self.location={}
        def csvsink(name,header):
            handle=(out/('check_'+name+'.csv')).open('x',encoding='utf8',newline='')
            self.details.append(handle)
            w=csv.writer(handle,lineterminator='\n')
            w.writerow(header.split())
            def record(*args):
                w.writerow([token(v)if isinstance(v,(tuple,list,dict)) else v for v in args])
            return record
        self.primary=csvsink('joint','model state design view reference graph ports_equal joint_equal')
        self.diffrow=csvsink('initial','model initial state view ref_joint graph_joint ref_change graph_change ref_keys graph_keys ref_outer graph_outer')
        self.cover=csvsink('coverage','model scope known channel term conditions support counterexamples first_support first_counter')
        self.stage=csvsink('prefix','model snapshot known channels designs state ref_joint graph_joint ref_fixed graph_fixed ref_need graph_need')
        self.log=csvsink('steps','model chain id mode view before state known design_count relevant requested source reply after remaining_designs open_states available stop differences')
        self.ctx=csvsink('ports','model field boundary bindings H_checks T_checks first_difference')
        self.recompute=csvsink('rebuilt','model snapshot known view state designs rebuilt updated agrees')
        self.hist=csvsink('restored' ,'gap full state restored ports_equal channels_equal')
        self.end=csvsink('order','model chain view order known end same_result')
    def fail(self,kind,**details):
        self.reasons.append(dict(location=self.location.copy(),kind=kind,**details))
    def require(self,actual,expected,kind,**details):
        if actual!=expected:self.fail(kind,expected=expected,actual=actual,**details)
    def family(self,sig,known,branches,values):
        # A separate finite rectangle interpreter, independent of the decision diagram.
        for name,pieces in branches.items():
            branch_stats=[{'ok':0,'bad':0,'yes':None,'no':None}for _ in pieces]
            for x,entries in values.items():
                for row in entries:
                    if not match(row['d'],known):continue
                    binding={**row['x'],**row['d']}
                    want=int(row['obs'][name])
                    covered=False
                    for n,piece in enumerate(pieces):
                        if not all(binding[k]in vs for k,vs in piece['when'].items()):continue
                        covered=True
                        data=branch_stats[n]
                        data['ok'if want else 'bad']+=1
                        key='yes'if want else 'no'
                        if data[key]is None:data[key]=binding
                    self.require(int(covered),want,'branch_union',component=name,bindings=binding)
            for item,data in zip(pieces,branch_stats):
                self.stats['expressions']+=1
                if data['bad']or not data['ok']:self.fail('branch_support',component=name,branch=item['id'],record=data)
                self.cover(sig,self.location['scope'],known,name,item['id'],item['when'],data['ok'],data['bad'],data['yes'],data['no'])
    def inspect(self,sig,m,values):
        g=Interpreter(m)
        self.location=dict(model=sig,scope='raw')
        snapshot=m['snapshots']
        row0=next(iter(values.values()))[0]
        keys=set(row0['d'])
        output=set(m['outputs'])
        self.require(sorted(output),sorted(row0['obs']),'observables')
        self.require(set(m['ports']),set(row0['ports']),'port_domain')
        self.require(set(m['contexts']),keys,'known_cells')
        if not output<=set(row0['obs']):raise ValueError(('unmapped observations',output-set(row0['obs'])))
        counts=Counter()
        for key,ctx in m['contexts'].items():
            B=ctx['B'];hd=ctx['H'];td=ctx['T']
            self.require(set(B), {'CTRL'} if len(keys)==2 else {'general','extend'},'region_outputs',key=key)
            self.require(set(hd),set(td),'context_component_set',key=key)
            self.require(set(hd)>=set().union(*scopes),True,'incomplete_context',key=key)
            start=len(self.reasons);n=ch=ct=0
            for rows in values.values():
                for row in rows:
                    bind={**row['x'],**row['d']}
                    n+=1
                    for name,idx in td.items():
                        actual=g.bit(idx,bind)
                        ct+=1
                        self.require(actual,row['obs'][name],'T',field=key,component=name,binding=bind)
                    for word,truth in row['H'].items():
                        held=dict(zip(['CTRL'] if len(keys)==2 else ['general','extend'],map(int,word)))
                        local={**bind,**{'@'+k:v for k,v in held.items()}}
                        for name,idx in hd.items():
                            actual=g.bit(idx,local)
                            ch+=1
                            self.require(actual,truth[name],'H',field=key,component=name,binding=local)
            counts['H']+=ch;counts['T']+=ct
            self.ctx(sig,key,B,n,ch,ct,self.reasons[start] if len(self.reasons)>start else None)
        if 'branches'in m:self.family(sig,{},m['branches'],values)
        if not m.get('branches',{}).get('phi'):self.fail('missing_system_conditions')
        for rows in values.values():
            for row in rows:
                x,d=row['x'],row['d'];bind={**x,**d}
                diag={k:g.bit(v,bind)for k,v in m['ports'].items()}
                self.require(diag,row['ports'],'ports',x=x,d=d)
                got={k:g.bit(v,bind)for k,v in m['outputs'].items()}
                self.require(got,{k:row['obs'][k]for k in got},'component_value',x=x,d=d)
                counts['port_values']+=len(diag)
                counts['output_values']+=len(got)
                if keys:
                    counts['primary_pairs']+=1
                    for names in scopes:
                        ref,new=vector(row['obs'],names),vector(got,names)
                        self.primary(sig,x,d,names,ref,new,int(diag==row['ports']),int(ref==new))
                        self.require(new,ref,'primary_joint',x=x,d=d,names=names)
                        counts['primary_vectors']+=1
        initial=set()
        for sid,z in snapshot.items():
            names=tuple(z['names']);known=z['known']
            self.location=dict(model=sig,scope=sid)
            self.require(set(known)<=keys,True,'unknown_field')
            self.require(set(z['byKey']),keys,'field_identities')
            self.require(set(z['sure']),set(names),'component_certainty')
            isinit=bool(keys) and not known and names in scopes and names not in initial
            if isinit:initial.add(names)
            if 'branches'in z:
                self.family(sig,known,z['branches'],values)
            summaries={}
            for word,rows in values.items():
                x=rows[0]['x'];options=[r for r in rows if match(r['d'],known)]
                assert options
                ref=sorted(spans(options,names));changed=sorted(distinguish(options,names))
                actual=sorted(v for v,idx in z['joint'].items()if g.bit(idx,x))
                var=sorted(k for k,idx in z['byKey'].items() if g.bit(idx,x))
                vary=g.bit(z['differ'],x)
                got=[]
                for j,name in enumerate(names):
                    allowed=[int(any(w[j]==v for w in ref))for v in '01']
                    required=[int(allowed==[1,0]),int(allowed==[0,1])]
                    cert=[g.bit(idx,x) for idx in z['sure'][name]]
                    self.require(cert,required,'sure',x=x,component=name,known=known)
                    got.append(cert.index(1) if 1 in cert else None)
                self.require(actual,ref,'joint',x=x,known=known)
                if known:
                    rebuilt=sorted({''.join(str(g.bit(m['outputs'][k],{**row['x'],**row['d']})) for k in names)for row in options})
                    self.require(actual,rebuilt,'post_vs_restart',known=known,x=x)
                    self.recompute(sig,sid,known,names,x,len(options),rebuilt,actual,int(rebuilt==actual==ref))
                    counts['recomputed']+=1
                self.require(vary,int(len(ref)>1),'difference',x=x,known=known)
                self.require(var,changed,'byKey',x=x,known=known)
                dref=dact=None
                if len(keys)==2:
                    dref=int(down(options,names))
                    if z.get('downstream')is not None:
                        dact=g.bit(z['downstream'],x)
                        self.require(dact,dref,'downstream',x=x)
                    elif isinit:self.fail('absent_downstream',x=x)
                summaries[word]=dict(allowed=len(options),changed=changed,joint=ref,actual=actual)
                if isinit:
                    counts['primary_initial']+=1
                    self.diffrow(sig,sid,x,names,ref,actual,int(len(ref)>1),vary,changed,var,dref,dact)
                self.stage(sig,sid,known,names,len(options),x,ref,actual,consensus(ref),got,changed,var)
                counts['snapshot_rows']+=1
            self.steps[sig,sid]=summaries
        if keys:self.require(initial==set(scopes),True,'missing_initial_observation',present=sorted(initial))
        self.modelstats[sig]=counts
        self.stats.update(counts)
        self.mains[sig]=g
    def sessions(self,inputs):
        answerbank=read(self.generated/'broker.json')
        evidence={};refusals=defaultdict(set)
        completed={};opposites=defaultdict(set);single=defaultdict(set)
        modes=Counter();ref_count=Counter()
        ledger=[]
        for line in (self.generated/'traces/sessions.jsonl').read_bytes().splitlines():
            if not line.strip():continue
            r=json.loads(line)
            sig,session,mode=r['model'],r['id'],r['mode']
            modes[mode]+=1
            chain=r['chain'];source=r['source']
            known=evidence.setdefault(chain,{})
            denied=refusals[chain,source]
            names=tuple(r['names']);states_=inputs[sig];snaps=self.mains[sig].m['snapshots']
            test=r['x'];words=sorted(states_)if test is None else [token(test)]
            pos=r['start'];start=pos;first=len(self.reasons)
            self.location=dict(model=sig,chain=chain,session=session)
            self.require(snaps[pos]['known'],known.copy(),'evidence_carry')
            self.require(tuple(snaps[pos]['names']),names,'first_scope')
            requested=[]
            def pending(sid):
                snapshots=self.steps[sig,sid]
                relevant={field for x in words for field in snapshots[x]['changed']}
                n=sum(len(snapshots[x]['joint'])>1 for x in words)
                return relevant,n,snapshots[words[0]]['allowed']
            init_fields,init_count,init_designs=pending(pos)
            agenda=answerbank.get(chain,{}).get(source,{})
            if mode=='single':
                self.require((known,sorted(denied)),({},[]),'not_reset')
                if len(r['steps'])>1:self.fail('repeated_single_request')
                for x in words:
                    single[sig,names].add((x,token(agenda)))
            for j,step in enumerate(r['steps']):
                self.location.update(step=j+1)
                prev=pos;idx=len(self.reasons);key=step['key'];value=step['value']
                requestable,affected,old_size=pending(pos)
                if key not in requestable:self.fail('irrelevant_request',key=key,prior=dict(known))
                if key in denied or key in known:self.fail('repeat_request',key=key)
                self.require(step['source'],source,'source')
                self.require(step['pre'],prev,'stage_order')
                self.require(value,agenda.get(key),'reply',key=key)
                wit=step['witness']
                if token(wit['x'])not in words:self.fail('witness_outside_scope',given=test,witness=wit['x'])
                ws=states_[token(wit['x'])]
                matched=[]
                for k in ('0','1'):
                    d=wit['d'+k];ans=wit['o'+k]
                    aa=[row for row in ws if row['d']==d and match(d,known)]
                    if len(aa)!=1:self.fail('witness_design',known=known.copy(),record=wit);continue
                    result=vector(aa[0]['obs'],names)
                    self.require(''.join(map(str,ans)),result,'witness_answer',record=wit)
                    matched.append(result)
                if len(set(matched))!=2:self.fail('witness_not_separating',record=wit)
                self.require(sorted(k for k,v in wit['d0'].items()if wit['d1'][k]!=v),[key],'witness_flip',record=wit)
                before=dict(known)
                if value is None:denied.add(key);ref_count['refusal']+=1
                else:known[key]=value;ref_count['receipt']+=1
                requested.append(key)
                pos=step['post']
                self.require(snaps[pos]['known'],known.copy(),'post_update')
                self.require(tuple(snaps[pos]['names']),names,'post_scope')
                remaining,count,new_size=pending(pos)
                self.log(sig,chain,session,mode,names,prev,test,before,old_size,sorted(requestable),key,source,value,pos,new_size,count,sorted(remaining-denied),'',len(self.reasons)-idx)
            self.require(pos,r['end'],'end_index')
            self.require(sorted(denied),sorted(r['blocked']),'inherited_refusals')
            remaining,count,new_size=pending(pos)
            if remaining-denied:self.fail('missed',keys=sorted(remaining-denied))
            self.require(r['stop'],'no_source' if count else 'determined','stop',answerable=sorted(remaining-denied))
            final=self.steps[sig,pos]
            if test is not None:
                expect=final[words[0]]['joint']
                self.require(sorted(r['result']['joint']),expect,'returned_joint')
                self.require(r['result']['bits'],consensus(expect),'returned_bits')
                if len(expect)>1 and None in consensus(expect)and consensus(expect)[0]!=None:
                    self.stats['partial_determinate_first']+=1
            else:self.require(r['result'],None,'global_result')
            self.log(sig,chain,session,mode,names,pos,test,known,new_size,sorted(remaining),'',source,'',pos,new_size,count,sorted(remaining-denied),r['stop'],len(self.reasons)-first)
            if mode=='batch' and test is None:
                signature=(sig,names,token(known))
                diag=[final[x]['actual']for x in words]
                old=completed.setdefault(signature,diag)
                self.require(diag,old,'answer_order_dependence')
                opposites[signature].add(tuple(requested))
                self.end(sig,chain,names,requested,known,pos,int(old==diag))
            ledger.append(dict(model=sig,id=session,mode=mode,scope=names,source=source,chain=chain,
                start=start,stop=r['stop'],final=pos,steps=len(r['steps']),affected_at_start=init_count,affected_at_end=count,
                design_count_at_start=init_designs,design_count_at_end=new_size,observed=test,
                initial_dependencies=sorted(init_fields),asked=requested,final_dependencies=sorted(remaining),
                final_knowledge=dict(known),first_issue=self.reasons[first] if first<len(self.reasons) else None))
        write(self.out/'check_sessions.json',ledger)
        self.stats.update(ref_count)
        self.stats.update({'sessions_'+m:n for m,n in modes.items()})
        self.location={'scope':'coverage'}
        orders=[]
        for (sig,names,k),seen in sorted(opposites.items()):
            orders.append(dict(model=sig,scope=names,facts=json.loads(k),sequences=sorted(seen)))
        write(self.out/'check_orders.json',orders)
        for sig,rows in inputs.items():
            dd=[rr['d']for rr in next(iter(rows.values()))]
            if len(dd)<=1:continue
            for names in scopes:
                for d in dd:
                    if any((x,token(d))not in single[sig,names]for x in rows):
                        self.fail('missing_reset_trial',model=sig,scope=names,design=d)
                    seq=opposites[sig,names,token(d)]
                    if not seq:self.fail('missing_batch',model=sig,scope=names,design=d)
                    if len(dd)>2 and not any(len(a)==2 and a[::-1]in seq for a in seq):
                        self.fail('missing_reversed_batch',model=sig,scope=names,design=d)
                if (sig,names,'{}')not in completed:self.fail('missing_refusal',model=sig,scope=names)
                if len(dd)>2:
                    for field in dd[0]:
                        for value in (0,1):
                            if (sig,names,token({field:value}))not in completed:
                                self.fail('missing_partial',model=sig,scope=names,field=field,value=value)
    def restoration(self,inputs):
        for gap,full in [('71448de55dce','a6de72a363ff'),('16e922fdc450','1d93a13e66f2')]:
            self.location={'gap':gap,'full':full}
            self.require(sorted(inputs[gap]),sorted(inputs[full]),'restore_inputs')
            a,b=self.mains[gap],self.mains[full]
            for x,rows in inputs[gap].items():
                sx=json.loads(x)
                zero,=[z['d']for z in rows if not any(z['d'].values())]
                ok=[]
                for key in ('ports','outputs'):
                    rebuilt={k:a.bit(idx,{**sx,**zero})for k,idx in a.m[key].items()}
                    direct={k:b.bit(idx,sx)for k,idx in b.m[key].items()}
                    ok.append(int(rebuilt==direct))
                    self.require(rebuilt,direct,'restored_'+key,x=sx)
                self.hist(gap,full,sx,zero,*ok)
                self.stats['restored_states']+=1

    def execute(self):
        try:
            reference=read(self.out/'reference.json')
            inputs={k:states(v)for k,v in reference.items()}
            for sig,grid in sorted(inputs.items()):
                m=read(self.generated/'models'/(sig+'.json'))
                self.inspect(sig,m,grid)
            self.restoration(inputs)
            self.sessions(inputs)
            for key,n in {'primary_pairs':928,'primary_vectors':2784,'primary_initial':744}.items():
                self.require(self.stats[key],n,'primary_count',counter=key)
        except Exception as e:
            self.fail('interpreter_exception',message=str(e),stack=traceback.format_exc())
            raise
        finally:
            for f in self.details:f.close()
            report=dict(counters=self.stats,models=self.modelstats,errors=len(self.reasons),
                        by_reason=Counter(r['kind']for r in self.reasons),first=self.reasons[:1])
            write(self.out/'check_failures.json',self.reasons)
            write(self.out/'check_summary.json',report)
            print(token({k:v for k,v in report.items()if k!='models'}))
        if self.reasons:raise SystemExit(2)
if __name__=='__main__':
    Audit(*(Path(p)for p in sys.argv[1:])).execute()
