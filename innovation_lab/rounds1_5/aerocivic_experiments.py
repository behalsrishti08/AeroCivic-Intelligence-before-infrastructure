import itertools, heapq, json
# Synthetic research inputs, not site measurements.
configs=[dict(pads=p,chargers=c,peak_mw=c*.5*u,utilization=u) for p,c,u in itertools.product(range(2,7),range(2,13),[.5,.75,1]) if c>=p and c*.5*u<=3 and p>=4]
pareto=[a for a in configs if not any(b['pads']>=a['pads'] and b['chargers']>=a['chargers'] and b['peak_mw']<=a['peak_mw'] and (b['pads']>a['pads'] or b['chargers']>a['chargers'] or b['peak_mw']<a['peak_mw']) for b in configs)]
# Evidence critic fixture: structured assertions, not LLM deliberation.
facts={'charger_count':8,'charger_kw':500,'rated_kw':4000,'utility_capacity_kw':None}
claims=[('rated_kw',4000),('rated_kw',3000),('utility_capacity_kw',4000),('charger_count',8)]
checks=[dict(field=k,value=v,status='unknown' if facts[k] is None else 'supported' if facts[k]==v else 'contradicted') for k,v in claims]
# Idealized disruption energy balance.
ripple=[dict(grid_mw=g,battery_mwh=2,duration_h=2,uncovered_mwh=max(0,(4-g)*2-2)) for g in [0,1,2,3,4]]
# Deterministic queue: 24 arrivals 5 minutes apart, 30-minute charging service.
def queue(n):
    free=[0]*n; heapq.heapify(free); waits=[]; finishes=[]
    for arrival in range(0,120,5):
        start=max(arrival,heapq.heappop(free)); waits.append(start-arrival); finishes.append(start+30); heapq.heappush(free,start+30)
    return dict(chargers=n,mean_wait_min=sum(waits)/len(waits),max_wait_min=max(waits),last_completion_min=max(finishes))
queues=[queue(n) for n in [2,4,6,8]]
# Synthetic event replay contract, not actual LangGraph events.
events=[dict(seq=i,stage=s,status='complete') for i,s in enumerate(['scenario','energy','evidence','impact','assurance'],1)]
assert all(e['seq']==i for i,e in enumerate(events,1)); assert len(configs)>0; assert all(a['peak_mw']<=3 for a in configs); assert checks[2]['status']=='unknown'; assert queues[-1]['max_wait_min']==0; assert ripple[-1]['uncovered_mwh']==0
result=dict(genesis={'candidates':165,'matching':len(configs),'pareto':pareto},council_fixture=checks,ripple=ripple,queue=queues,mission_control_fixture=events)
print(json.dumps(result,indent=2))
