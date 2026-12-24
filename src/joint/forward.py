"""Post-seal local-table oracle. No generator imports or access to its records.
Run from the replay folder. Historical answers are read only after the forward
tables have been materialized. X is matched as a state map, not a row number.
"""
from pathlib import Path
from itertools import product
from collections import defaultdict, Counter
from hashlib import sha256
import csv, gzip, json, sys

BASE = Path(__file__).resolve().parent
PUB = BASE.parents[1] / 'models' / 'J' / 'public'
HIST = BASE / 'history'
NORMAL = 'table.CTRL|ok|*0'
UNTIMELY = 'table.CTRL|Untimely_Braking|*0'
LOW = 'EV|ok|10'
U = '71448de55dce'
L = '16e922fdc450'
UF = 'a6de72a363ff'
LF = '1d93a13e66f2'
G = '2cba48ce6e29'
R_IDS = {UF:'ebe757733e', U:'167596f063', L:'2e90a6ef7a',
         LF:'5204502cf3', G:'31257e5f22'}
S_PORTS = {'Pilot':'Pilot.CMD_Output', 'Pedals':'Pedals.CMD_Output',
           'EPWR':'EPWR.Power_Output', 'HPS':'HPS.Hydraulic_Output',
           'CTRL':'CTRL.CMD_Output', 'Actuation':'Actuation.CMD_Output',
           'Wheels':'Wheels.Wheel_Status', 'OUT':'Observer.hit'}
UNT = 'Untimely_Braking'
LOSS = 'Loss_Braking'


def read(p):
    return json.loads(p.read_bytes())


def serial(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def put(p, v):
    with p.open('x', encoding='utf8', newline='\n') as dest:
        dest.write(serial(v) + '\n')


def table(p, header, rows):
    with p.open('x', encoding='utf8', newline='') as dest:
        writer = csv.writer(dest, lineterminator='\n')
        writer.writerow(header.split())
        for row in rows:
            writer.writerow([serial(z) if type(z) in (dict, list, tuple) else z for z in row])


def cart(axes):
    for seq in product(*axes.values()):
        yield dict(zip(axes, seq, strict=True))


def response(rule, state, values, design):
    # Evaluate all matching rows, retaining overlapping rules of equal value.
    hits = set()
    for s, pattern, result in rule['rows']:
        if s == '*' or s == state:
            if all(p == '*' or int(p) == v for p, v in zip(pattern, values, strict=True)):
                hits.add(int(result))
    if len(hits) == 1:
        return hits.pop()
    if not hits:
        # Only the three experiment-authorized groups of missing input cells.
        if rule['id'] == 'table.CTRL' and values[1] == 0:
            return design[{'ok':NORMAL, UNT:UNTIMELY}[state]]
        if rule['id'] == 'EV' and state == 'ok' and values == (1, 0):
            return design[LOW]
    raise ValueError((rule['id'], state, values, hits))


def wiring(model, bind):
    # Hand-assigned local rules on the provided designers' connection endpoints.
    rules = {q['id']:q for q in model['rules']}
    cells = []
    seen = set()
    for name, label in bind.items():
        r = rules[label]
        node = model['nodes'][name]
        assert node['type'] in r['types']
        assert all(node['features'][k] in v for k, v in r['when'].items())
        pin = {v['role']:v['src'] for v in node['links'].values()}
        assert len(pin) == len(node['links']) and set(pin) == set(r['pins'])
        src = [pin[k] for k in r['pins']]
        assert set(src) <= seen
        own = node['asset'] if label == 'EV' else node['axis']
        cells.append((name, r, own, src))
        seen.add(name)
    assert seen == set(model['nodes'])
    return cells


def propagate(cells, x, d, boundary):
    y = {}
    for name, rule, own, src in cells:
        if name in boundary:
            y[name] = boundary[name]
        else:
            state = x[own] if own else '*'
            y[name] = response(rule, state, tuple(y[s] for s in src), d)
    return y


def observe(case, x, y):
    phi = y['OUT']
    if case == G:
        b = y['general']
        assert phi == int(not any(y[k] for k in ('front','left','right')))
        return dict(phi=phi, chi=int(phi and b and x['extend']=='zero'), p=b)
    p, h, act, wheel = [y[k] for k in ('CTRL','HPS','Actuation','Wheels')]
    assert wheel == act
    if case in (LF, L):
        assert y['Pilot'] == 1 and phi == 1 - wheel
        return dict(phi=phi, chi=int(phi and h and x['Actuation']==LOSS and p and not act), p=p)
    assert y['Pilot'] == 0 and phi == wheel
    actuator = bool(h and x['Actuation']==UNT and act)
    followed = bool(x['Actuation']=='ok' and p and h and act)
    controller = bool(x['CTRL']==UNT and y['EPWR'] and p)
    pedal = bool(x['Pedals']==UNT and y['Pedals'])
    passed = bool(x['CTRL']=='ok' and y['EPWR'] and p)
    return dict(phi=phi, chi=int(phi and actuator and not p), p=p,
                A=int(phi and actuator), C=int(phi and controller and followed),
                T=int(phi and pedal and passed and followed))


def make(case):
    model = read(PUB / (case+'.json'))
    axes = {k:v['values'] for k,v in model['axes'].items()}
    if case == G:
        bind = {'hyd':'supply', 'generalDrive':'level', 'extendDrive':'level',
                'general':'EV','extend':'EV','front':'K3.pass','left':'K3.pass',
                'right':'K3.pass','OUT':'all-absent'}
        for k in ('general', 'extend'):
            assert model['nodes'][k]['catalog']==['zero']
            axes[k] = ['ok','zero']
        variables = {LOW:(0,1)}
        cuts = ('general','extend')
    else:
        bind = {'Pilot':'external', 'Pedals':'table.Pedals','EPWR':'table.EPWR',
                'HPS':'table.HPS','CTRL':'table.CTRL','Actuation':'table.Actuation',
                'Wheels':'table.Wheels','OUT':'diff'}
        variables = {NORMAL:(0,1), UNTIMELY:(0,1)} if case in (U,L) else {}
        cuts = ('CTRL',)
    cells = wiring(model, bind)
    for x in cart(axes):
        H = {}
        if variables:
            for values in product((0,1), repeat=len(cuts)):
                b = dict(zip(cuts,values,strict=True))
                H[''.join(map(str,values))] = observe(case,x,propagate(cells,x,{},b))
        for design in cart(variables):
            y = propagate(cells, x, design, {})
            row = dict(x=x,d=design,ports=y,obs=observe(case,x,y))
            if H:
                row['H'] = H
                assert H[''.join(str(y[p]) for p in cuts)] == row['obs']
            yield row


if __name__=='__main__':
 out=Path(sys.argv[1]);out.mkdir(parents=True)
 put(out/'reference.json',{k:list(make(k)) for k in R_IDS})
