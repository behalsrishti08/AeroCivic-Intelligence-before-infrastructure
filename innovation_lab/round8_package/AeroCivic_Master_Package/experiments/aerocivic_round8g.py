import random,json, numpy as np
from pathlib import Path
from aerocivic_round8f import scenario
GROUPS=['fresh','shifted','depleted','charger_failure','burst','combined']
DESIGNS={'A':(2,2,'fcfs'),'B':(2,2,'edf'),'C':(1,1,'fcfs'),'D':(1,1,'edf')}
def make(seed,group):
 r=random.Random(seed+8000000);j,f,s,d,l=scenario(seed,group in ('shifted','combined'));soc=r.choice([.25,.5,.75]) if group in ('depleted','combined') else 1;lost=r.choice([1,2]) if group in ('charger_failure','combined') else 0
 if group in ('burst','combined'):
  a=0;new=[]
  for _,e,deadline in j:
   a+=r.choice([0,0,1]);new.append((a,e,a+e+r.choice([3,6,10,15])))
  j=new
 return j,f,s,d,l,soc,lost

def run(sc,design):
 j,first,second,dur,low,frac,lost=sc;s,b,p=design;soc=int(s*24*frac);initial=soc;rem=[x[1] for x in j];f=[96]*24
 for t in range(96):
  phase=1 if first<=t<first+5 else 2 if second<=t<second+dur else 0;cap=min(8,low) if phase else 8;c=8-lost if phase else 8
  av=[i for i in range(24) if j[i][0]<=t and rem[i]];mb=min(b*2,soc,max(0,min(c,len(av))-cap)) if phase else 0
  sel=sorted(av,key=lambda i:(j[i][2],i) if p=='edf' else (j[i][0],i))[:min(c,cap+mb)];used=max(0,len(sel)-cap);assert 0<=used<=soc and used<=b*2 and len(sel)<=c;soc-=used
  for i in sel:
   rem[i]-=1
   if not rem[i]:f[i]=t+1
  if not any(rem):break
 on=sum(not rem[i] and f[i]<=j[i][2] for i in range(24))/24*100;turn=sum(f[i]-j[i][0] for i in range(24))*5/24;complete=sum(x==0 for x in rem)
 return [on,turn,complete,int(on>=90 and turn<=50 and complete==24),(initial-soc)*500/12]
def main():
 rng=np.random.default_rng(13);out={};records={}
 for k,g in enumerate(GROUPS):
  seeds=list(range(1500000+k*1000,1500500+k*1000));scs=[make(i,g) for i in seeds];a={n:np.array([run(sc,d) for sc in scs]) for n,d in DESIGNS.items()};records[g]={'seeds':seeds,'metrics':{n:v.tolist() for n,v in a.items()}};out[g]={n:v.mean(axis=0).tolist() for n,v in a.items()}
  ix=rng.integers(0,len(seeds),(2000,len(seeds)));out[g]['paired_ci']={pair:np.percentile((a[x]-a[y])[ix].mean(axis=1),[2.5,97.5],axis=0).tolist() for pair,x,y in [('D-C','D','C'),('D-A','D','A'),('B-A','B','A')]}
 Path(__file__).with_name('aerocivic_round8g_results.json').write_text(json.dumps({'designs':DESIGNS,'metric_order':['on_time_pct','turnaround_min','complete','scenario_pass_fraction','battery_kwh'],'summary':out,'records':records},indent=2));print(json.dumps(out))
if __name__=='__main__':main()
