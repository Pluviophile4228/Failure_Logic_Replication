"""Constructive projection of P5-O/1. No read access to any saved vector."""
from fractions import Fraction as Q
from collections import defaultdict

def require(test,why):
    if not test:raise ValueError(why)

def build_cuts(model):
    """Successive minimal transversals. Multiplicity is retained in the source index."""
    n=len(model['order'])
    bit={e:1<<(n-1-i) for i,e in enumerate(model['order'])}
    pool={0};groups=defaultdict(list)
    for p in model['paths']:
        m=sum(bit[e] for e in set(p['events']))
        groups[m].append(p['id'])
    stages=[]
    for mask,ids in groups.items():
        draft={j|b for j in pool for b in bit.values() if b&mask}
        pool={j for j in draft if not any(h!=j and h&j==h for h in draft)}
        stages.append(dict(path_ids=ids,blockers=mask,front=sorted(pool)))
    return sorted(pool),stages

def configure(data,m):
    c=data['p5'];a=data['assumption'];g=data['sfha'][data['goal_id']]
    must={'new_demand','no_other_source','no_bypass','bindings_accepted','wheel_contract',
          'aggregate_contract','landing_manual','wet','same_reference'}
    require(c['relation']=='P5-O/1' and must==set(c['enabled'])==set(c['conditions'])
        and c['no_residual_pressure'] is True and c['no_retained_clamp'] is True,'P5 premises')
    require(set(c['rules'])=={'window','modes','storage','cut','bank','wheel','capacity','target'},'contract version')
    require(g['unit']=='percent_loss' and g['quantity']==c['admission']['quantity'] and
        g['phase']==data['assumptions']['phase']=='landing' and data['assumptions']['pressure_demand']=='manual'
        and data['goal_id']==c['admission']['target'] and g['threshold']==m['threshold'],'target alignment')
    require(all(data['assumptions'][k] is True for k in ('faultsPersist','componentBindingsAccepted',
           'validNewDemand','noUsableResidual')),'premise missing')
    require(a['status']=='SYNTHETIC_REVOCABLE' and a['constraint']=='residual_ratio_at_most' and
         a['when']=='nonempty_survivors_subset' and a['select']['side']=='$side','assumption schema')
    require(len(m['order'])==len(set(m['order'])) and set(m['order'])==set(m['events']),'identity')
    actual=set()
    for p in m['paths']:
        require(c['bank_by_mode'][p['mode']]==p['bank'],'bank')
        actual.add((p['wheel'],p['bank']))
    require(actual=={(w,b)for b in m['banks'] for w in m['wheels']} and actual,'empty bank')
    req=1-Q(str(m['threshold']))/100
    require(0<req<1,'loss ratio')
    return req

def cells(span,t):
    if span is None:return [{'u':None,'domain':'off'}]
    l,r=map(Q,span)
    require(0<=l<=r,'parameter range')
    # U independent of u. In each region the strictly positive witness test has constant truth.
    if l<=t<r:windows=[(l,t,'['),(t,r,'(')]
    else:windows=[(l,r,'[')]
    return [dict(u=str(b),domain=f'{left}{a},{b}]')for a,b,left in windows]

class Project:
    def __init__(self,m,t,side,selector,cell):
        self.m=m;self.t=t
        self.u=Q(cell['u']) if cell['u'] is not None else None
        self.order=m['order']
        self.edge={p['id']:p for p in m['paths']}
        self.family={i for i,p in self.edge.items() if p['side']==side and p['mode']==selector['mode']}
        require(len(self.edge)==len(m['paths']) and self.family,'missing or duplicate paths')
        self.bank_ids={p['wheel']+'/'+p['bank'] for p in self.edge.values()}
    def describe(self,x):
        bits=format(x,'0%db'%len(self.order))
        present=[e for b,e in zip(bits,self.order)if b=='1']
        open_paths=[i for i,p in self.edge.items()if not set(present).intersection(p['events'])]
        trigger=bool(open_paths) and set(open_paths)<=self.family
        cap=Q(0) if not open_paths else self.u if trigger else None
        return dict(bits=bits,effective=present,U=open_paths,family_only=trigger,
             bound=None if cap is None else str(cap),
             basis='zero-force' if not open_paths else 'H-U' if trigger and self.u is not None else 'unbounded')
    def realize(self,description,rho):
        # The shapes assign every bank and wheel using false by default, specified explicitly.
        # Window units and reference one are mathematical normalizations only.
        feed=[];wheels=[];port=None
        if rho>0:
            port=description['U'][0];p=self.edge[port]
            wheels=[p['wheel']];feed=[p['wheel']+'/'+p['bank']]
        cap=description['bound']
        require(rho>=0 and (cap is None or rho<=Q(cap)), 'bound')
        require((rho>0)==bool(wheels),'aggregate')
        require(not feed or (port in description['U'] and feed[0] in self.bank_ids),'bank implication')
        return dict(fixed='P5-neutral',effective_equals_occurs=description['effective'],
            candidate_for_free_bank=port,only_nondry=feed,only_effective_wheels=wheels,
            residual=str(rho),reference='1',target=rho<=self.t)
    def answer(self,op,x):
        require(op in ('FEAS','BAD','EXACT_BAD') and 0<=x<2**len(self.order),'invalid request')
        desc=self.describe(x)
        rec=dict(state=desc)
        if op=='FEAS':
            rec.update(reply='YES',why='exact zero response',witness=self.realize(desc,Q(0)))
            return rec
        top=Q(desc['bound']) if desc['bound'] is not None else None
        if top is not None and top<=self.t:
            # U only loses members when other effective events are added.
            rec.update(reply='NO',why=desc['basis'],scope='exact' if op=='EXACT_BAD' else
                'every superset has no survivors or retains only the same bounded family')
        else:
            # Explicit strictly positive value in the admissible interval.
            rho=(self.t+(top if top is not None else Q(1)))/2
            w=self.realize(desc,rho)
            require(not w['target'],'strict counterexample')
            rec.update(reply='YES',why='exact witness also witnesses positive term',witness=w)
        return rec
