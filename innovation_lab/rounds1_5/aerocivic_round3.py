import itertools,json,random
from pathlib import Path

def simulate(n,grid,battery,interval=5,remaining=0.5,duration=120,lost=0,seed=0):
    r=random.Random(seed); arrivals=sorted(max(0,i*interval+r.choice([-5,0,5])) for i in range(24)); pending=[]; active=[]; waits=[]; soc=battery*1000; i=done=0; energy=0
    for t in range(0,1440,5):
        while i<len(arrivals) and arrivals[i]<=t: pending.append(arrivals[i]); i+=1
        disrupted=30<=t<30+duration
        cap=grid*1000*(remaining if disrupted else 1); extra=min(1000,soc*12) if disrupted else 0
        slots=min(n-(lost if disrupted else 0),int((cap+extra+1e-8)//500))
        while pending and len(active)<slots:
            waits.append(t-pending.pop(0)); active.append(6)
        served=min(slots,len(active)); power=served*500; soc-=max(0,power-cap)/12; energy+=power/12
        assert soc>=-1e-6
        active=[v-(j<served) for j,v in enumerate(active)]; done+=active.count(0); active=[v for v in active if v>0]
        if done==len(arrivals): break
    if done==24: assert abs(energy-6000)<1e-6
    return {'wait':max(waits,default=1440),'finish':t+5,'done':done,'pass':done==24 and max(waits,default=1440)<=45 and t+5<=240}

def main():
    designs={'baseline':(8,4,0),'alternative':(7,4,2),'reinforced':(8,4,3)}; rows=[]
    for name,d in designs.items():
        for interval,remaining,duration,lost in itertools.product([3,4,5,6,7],[0,.25,.5,.75,1],[30,60,120,180],[0,1,2]):
            runs=[simulate(*d,interval,remaining,duration,lost,s) for s in range(10)]
            rows.append(dict(design=name,interval=interval,remaining=remaining,duration=duration,lost=lost,passes=sum(x['pass'] for x in runs),worst_wait=max(x['wait'] for x in runs),worst_finish=max(x['finish'] for x in runs)))
    out={'runs':len(rows)*10,'rows':rows}; Path(__file__).with_name('aerocivic_round3_results.json').write_text(json.dumps(out,indent=2))
    for name in designs:
        rr=[x for x in rows if x['design']==name]; print(name,len(rr),sum(x['passes']==10 for x in rr),sum(x['passes'] for x in rr)); print('slice',[(x['remaining'],x['passes'],x['worst_wait']) for x in rr if x['interval']==5 and x['duration']==120 and x['lost']==0]); print('demand',[(x['interval'],x['passes'],x['worst_wait']) for x in rr if x['remaining']==.5 and x['duration']==120 and x['lost']==0]); print('loss',[(x['lost'],x['passes'],x['worst_wait']) for x in rr if x['remaining']==.5 and x['duration']==120 and x['interval']==5]); print('duration',[(x['duration'],x['passes'],x['worst_wait']) for x in rr if x['remaining']==.5 and x['lost']==0 and x['interval']==5])
if __name__=='__main__':main()
