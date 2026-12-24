"""Single-demand closure. Existential options are not facts supplied by the engineering record."""
def close(c,seed,policy):
 s=set(seed);proof=[]
 for change in range(len(c['responses'])+1):
  n=len(s)
  for name,need,out,ref in c['responses']:
   if name in ('I','D') and name!=policy:continue
   if 'stuck' in s and out in c['selector']['forbids']:continue
   if out not in s and set(need)<=s:
    s.add(out);proof.append([name,out])
  if n==len(s):break
 assert all(not set(a)<=s for a in c['exclusions'])
 assert 'stuck' not in s or not set(c['selector']['forbids'])&s
 return s,proof

def seed_state(c,m,d):
 s={'manual_landing_demand'}
 for mode,flag in c['roles'].items():
  # A shared effective blocker before branching can take out a service.
  paths=[p for p in m['paths'] if p['mode']==mode]
  shared=set.intersection(*(set(p['events']) for p in paths))
  for k in shared.intersection(d['effective']):
   e=m['events'][k]
   if 'type' in e and (e['type']=='pressure-source' or (mode==c['selector']['initial'] and e['scope']=='common')):
    s.add(flag)
    if mode=="NORMAL" and e["type"]=="pressure-source":s.add("hyd1_lost")
 if any('key' in m['events'][k] for k in d['effective']):s.add('stuck')
 return s

def candidate(c,m,d,policy,mode,trigger,strict):
 # Witness completion for a positive response. Never used as measured data.
 base=seed_state(c,m,d)
 s=set(base);normal='normal_lost' not in s
 if mode=='NORMAL':
  if not normal:return 'normal service blocked'
  s.update(['normal_in_use','hyd1_available'])
 else:
  if trigger=='auto':
   if normal:return 'no assumed automatic trigger'
   s.add('normal_low_at_selector') # independent sensing completion
  else:s.add('manual_changeover')
  if 'stuck' not in s:s.update(['selector_follows_design','opening_in_time'])
  if mode=='ALTERNATE':
   if 'hyd2_lost' in s:return 'source unavailable'
   s.update(['source_adequate','pressure2_high'])
  if mode=='EMERGENCY':
   if normal:return 'no loss of normal service'
   if strict and 'hyd2_lost' not in s:return 'no sustained loss under stronger guard'
   if 'storage_lost' in s:return 'outlet unavailable'
   s.update(['hyd2_unavailable_now','hyd2_low','prior_full_charge_completed','retention_to_demand','healthy',
             'demand_within_design','emergency_timely'])
 live=[p for p in m['paths'] if p['mode']==mode and p['id'] in d['U']]
 facts,proof=close(c,s,policy)
 if c['modes'][mode] not in facts:return 'no '+c['modes'][mode]
 if not live:return 'no usable path'
 completion={'command','transfer','stable_by_W'}
 after,delivery=close(c,facts|completion|{'drive'},policy)
 assert 'delivered' in after
 # Actual use of one bank suffices for existence, no independent histories at other banks.
 used=live[0]
 state=dict(phase='demand',normal_in_use=mode=='NORMAL',hyd1_available='hyd1_available' in facts,
            reserve_in_use=mode!='NORMAL',hyd2_available=False if 'hyd2_unavailable_now' in facts else ('pressure2_high' in facts or None),
            normal_available=normal,manually_selected='manual' in facts,
            normal_pressure_low='normal_low_at_selector' in facts,
            deliverable_at_demand='deliverable_at_demand' in facts)
 if mode=='NORMAL':del state['hyd2_available']
 else:del state['hyd1_available']
 if mode=='EMERGENCY':
  assert 'hyd2_unavailable_now' in facts and 'hyd2_low' in facts
  state['storage_action']='release'
 def holds(q):return all(k in state and state[k]==v for k,v in q.items())
 assert not any(holds(a['when'])for a in m['excluded_design_states'])
 assert all(holds(a['requires'])for a in used['proof']['links'])
 entry=next(b['entry'] for b in m['bindings']if b['id']==used['binding_id'])
 assert any(holds(q)for q in entry['any_of'])
 assert not set(used['events'])&set(d['effective'])
 return dict(mode=mode,from_faults=sorted(base),added=sorted(s-base|completion),closure=proof+[['join',used['id']]]+delivery,
  selector='NORMAL' if 'open' not in facts else 'RESERVE',context=state,route=used['id'],source=used['source'],
  coherent_options=[p['id']for p in live],positive_bank=used['wheel']+'/'+used['bank'],force=used['wheel'])

def trials(c,m,d,policy,strict):
 out={}
 for mode in m['modes']:
  for trigger in (['initial'] if mode=='NORMAL' else ['auto','manual']):
   out[mode+'/'+trigger]=candidate(c,m,d,policy,mode,trigger,strict)
 return out

def history(c,m,cases):
 results={}
 for item in cases:
  f=item['facts'];known={k for k,v in f.items()if v is True}
  s,proof=close(c,known,None)
  rows=[];side={};gates={'faults_persist','failure_binding_valid','all_sources_covered'}
  for wheel in m['wheels']:
   for bank in m['banks']:
    paths=[p for p in m['paths']if p['wheel']==wheel and p['bank']==bank]
    label=paths[0]['side'];ref=label+'/'+bank
    blocked=all(set(p['events'])&set(item['faults'])for p in paths)
    possible=[]
    for p in paths:
     if p['mode']=='ALTERNATE' and not set(p['events'])&set(item['faults']):
      need={'ready','source_adequate','pedal_command_'+label,'downstream_transfer_'+label}
      if need<=s:possible.append(p['id'])
    coarse='DRY' if blocked and gates<=s else 'CAN_FEED' if possible else 'UNKNOWN'
    assert side.setdefault(ref,coarse)==coarse
    # No quantifier lifting from a side representative. Re-bind directly on O.
    fine='DRY' if blocked and gates<=s else 'UNKNOWN'
    with_p5='DRY' if blocked and 'faults_persist' in s else 'CAN_FEED' if possible else 'UNKNOWN'
    rows.append(dict(wheel=wheel,bank=bank,group=ref,paths=[p['id'] for p in paths],independent_O_section=fine,
                 if_P5_and_lift=with_p5,requires_lift_for_feed=possible))
  results[item['id']]=dict(input=item,key=c['scope'],facts=sorted(s),rules=proof,representative=side,fine=rows,
   window_feed='UNKNOWN' if not all(x['independent_O_section']=='DRY' for x in rows) else 'DRY_if_O_coverage',
   missing_positive=sorted({'pressure2_high','command','transfer','stable_by_W'}-s) if any(x['requires_lift_for_feed'] for x in rows) else [],
   actual_TL='UNKNOWN',if_P5_and_lift='TL' if all(x['if_P5_and_lift']=='DRY'for x in rows) else 'UNKNOWN',
   extra=['O detailed source/port coverage and persistent binding','P5 including retention exclusions',
          'for any positive W lift: pressure2_high, side command and transfer each valid for named wheel, stable_by_W'])
 return results
