import random, itertools, json, statistics
from pathlib import Path
# Synthetic 5-minute time-step FCFS charging, 250 kWh per job, 500 kW per active charger.
def simulate(arrivals,n,grid,battery, outage=False):
    pending=[]; active=[]; waits=[]; done=0; energy=0; peak=0; soc=battery*1000; used=0; i=0
    for t in range(0, 1440,5):
        while i<len(arrivals) and arrivals[i]<=t: pending.append(arrivals[i]); i+=1
        cap=grid*1000*(.5 if outage and 30<=t<150 else 1)
        # battery discharge limited to 1 MW; no recharge; reserve for disruption only
        extra=min(1000,soc*12) if outage and 30<=t<150 else 0
        slots=min(n,int((cap+extra)//500))
        while pending and len(active)<slots:
            a=pending.pop(0); waits.append(t-a); active.append(6)
        served=min(slots,len(active)); power=served*500; draw=max(0,power-cap)/12
        soc-=draw; used+=draw; peak=max(peak,power); energy+=power/12
        active=[v-1 if j<served else v for j,v in enumerate(active)]
        done+=active.count(0); active=[v for v in active if v>0]
        if done==len(arrivals): break
    assert abs(energy-done*250)<1e-6 if done==len(arrivals) else True
    return dict(done=done,mean_wait=statistics.mean(waits) if waits else 1440,max_wait=max(waits,default=1440),finish=t+5,peak_kw=peak,battery_kwh=round(used,3))
def main():
    cases={'regular':list(range(0,120,5)),'burst':sorted([i*5 for i in range(24)]+[30,35,40,45,50,55])}
    for seed in range(20):
        r=random.Random(seed); cases[f'jitter_{seed}']=sorted(max(0,i*5+r.choice([-5,0,5])) for i in range(24))
    rows=[]
    for n,g,b in itertools.product(range(4,11),[2,3,4],[0,1,2]):
        normal=[simulate(a,n,g,b) for a in cases.values()]; stress=[simulate(a,n,g,b,True) for a in cases.values()]
        row=dict(chargers=n,grid_mw=g,battery_mwh=b,normal_worst_wait=max(x['max_wait'] for x in normal),stress_worst_wait=max(x['max_wait'] for x in stress),normal_worst_finish=max(x['finish'] for x in normal),stress_worst_finish=max(x['finish'] for x in stress),all_complete=all(x['done']==len(a) for runs in [normal,stress] for x,a in zip(runs,cases.values())))
        row['passes']=row['all_complete'] and row['normal_worst_wait']<=20 and row['stress_worst_wait']<=45 and row['stress_worst_finish']<=240
        rows.append(row)
    feasible=[r for r in rows if r['passes']]; keys=['chargers','grid_mw','battery_mwh']; pareto=[a for a in feasible if not any(all(b[k]<=a[k] for k in keys) and any(b[k]<a[k] for k in keys) for b in feasible)]
    assert simulate(cases['regular'],6,3,0)['max_wait']==0
    assert simulate(cases['regular'],4,2,0)['max_wait']==50
    out=dict(designs=len(rows),patterns=len(cases),runs=len(rows)*len(cases)*2,passing=len(feasible),pareto=pareto,baseline=next(r for r in rows if (r['chargers'],r['grid_mw'],r['battery_mwh'])==(8,4,0)),rows=rows)
    Path(__file__).with_name('aerocivic_round2_results.json').write_text(json.dumps(out,indent=2)); print(json.dumps({k:v for k,v in out.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
