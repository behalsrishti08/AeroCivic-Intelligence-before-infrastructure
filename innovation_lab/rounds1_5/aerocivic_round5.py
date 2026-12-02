import itertools,json,random
from pathlib import Path

def simulate(n,grid,battery,interval=5,remaining=0.5,duration=120,lost=0,seed=0, discharge_mw=1):
    r=random.Random(seed); arrivals=sorted(max(0,i*interval+r.choice([-5,0,5])) for i in range(24)); pending=[]; active=[]; waits=[]; soc=battery*1000; i=done=0; energy=0
    for t in range(0,1440,5):
        while i<len(arrivals) and arrivals[i]<=t: pending.append(arrivals[i]); i+=1
        disrupted=30<=t<30+duration
        cap=grid*1000*(remaining if disrupted else 1); extra=min(discharge_mw*1000,soc*12) if disrupted else 0
        slots=min(n-(lost if disrupted else 0),int((cap+extra+1e-8)//500))
        while pending and len(active)<slots:
            waits.append(t-pending.pop(0)); active.append(6)
        served=min(slots,len(active)); power=served*500; soc-=max(0,power-cap)/12; energy+=power/12
        assert soc>=-1e-6
        active=[v-(j<served) for j,v in enumerate(active)]; done+=active.count(0); active=[v for v in active if v>0]
        if done==len(arrivals): break
    if done==24: assert abs(energy-6000)<1e-6
    return {'wait':max(waits,default=1440),'finish':t+5,'done':done,'pass':done==24 and max(waits,default=1440)<=45 and t+5<=240}


conditions=list(itertools.product([4,5,6],[.25,.5,.75],[60,120],[0,1,2]))
train=range(10); holdout=range(100,120)
def evaluate(d,seeds):
    n,g,b,p=d
    runs=[simulate(n,g,b,*c,s,discharge_mw=p) for c in conditions for s in seeds]
    return dict(design=d,passed=sum(r["pass"] for r in runs),total=len(runs),
                worst_wait=max(r["wait"] for r in runs),worst_finish=max(r["finish"] for r in runs))
def main():
    space=list(itertools.product(range(6,11),[4,5,6,7],range(5),[1,2,3,4]))
    rows=[evaluate(d,train) for d in space]
    feasible=[r for r in rows if r["passed"]==r["total"]]
    frontier=[r for r in feasible if not any(q["design"]!=r["design"] and all(a<=b for a,b in zip(q["design"],r["design"])) for q in feasible)]
    validation=[evaluate(r["design"],holdout) for r in frontier]
    baseline=evaluate((8,8,2,1),train)
    original=evaluate((7,4,2,1),train)
    out=dict(rows=rows,frontier=frontier,holdout=validation,baseline=baseline,original=original,conditions=conditions,train_seeds=list(train),holdout_seeds=list(holdout),feasible=len(feasible),runs=(len(rows)+2)*540+len(validation)*1080)
    Path(__file__).with_name("aerocivic_round5_results.json").write_text(json.dumps(out,indent=2))
    print("Designs",len(rows),"passing",len(feasible),"runs",out["runs"])
    print("Original",original,"Round 4",baseline)
    print("Frontier",frontier)
    print("Held out",validation)
if __name__=="__main__":main()
