import random,itertools,json,statistics as st
from pathlib import Path
# Same five-minute, 500 kW slots as 8D/E. Fixed infrastructure per design.
P=['fcfs','edf','laxity','shortest','reserve_laxity','hybrid']
def scenario(seed,shift=False):
 r=random.Random(seed);a=0;j=[]
 for i in range(24):
  a+=r.choice([0,0,1,3] if shift else [0,1,2]);e=r.choice([3,5,8,10] if shift else [3,4,6,8,9]);j.append((a,e,a+e+r.choice([3,6,10,15])))
 first=r.choice([3,5]);second=r.choice([13,17,21]);dur=r.choice([5,13] if shift else [7,10]);low=r.choice([0,1,2]);return j,first,second,dur,low

def run(sc,d,p):
 j,first,second,dur,low=sc;c,g,s,b=d;grid=g*2;soc=s*24;initial=soc;rem=[x[1] for x in j];f=[96]*24
 for t in range(96):
  phase=1 if first<=t<first+5 else 2 if second<=t<second+dur else 0;cap=min(grid,low) if phase else grid
  av=[i for i in range(24) if j[i][0]<=t and rem[i]]
  mb=min(b*2,soc,max(0,min(c,len(av))-cap)) if phase else 0
  if p=='reserve_laxity' and phase==1:mb//=2
  mode=p
  if p=='hybrid':mode='edf' if any(j[i][2]-t-rem[i]<=2 for i in av) else 'shortest'
  if mode=='fcfs':key=lambda i:(j[i][0],i)
  elif mode=='edf':key=lambda i:(j[i][2],i)
  elif mode=='shortest':key=lambda i:(rem[i],j[i][2],i)
  else:key=lambda i:(j[i][2]-t-rem[i],i)
  sel=sorted(av,key=key)[:min(c,cap+mb)];used=max(0,len(sel)-cap);assert used<=soc and used<=b*2 and len(sel)<=c;soc-=used
  for i in sel:
   rem[i]-=1
   if not rem[i]:f[i]=t+1
  if not any(rem):break
 return [sum(not rem[i] and f[i]<=j[i][2] for i in range(24))/24*100, sum(f[i]-j[i][0] for i in range(24))*5/24, (initial-soc)*500/12, sum(x==0 for x in rem)]
def evaluate(d,p,scs):
 a=[run(sc,d,p) for sc in scs];return [st.mean(x[k] for x in a) for k in range(4)]
def main():
 train=[scenario(i) for i in range(910000,910040)];held=[scenario(i) for i in range(920000,920200)];shift=[scenario(i,True) for i in range(930000,930200)]
 designs=list(itertools.product([4,6,8,10],[2,3,4,5],[1,2,3,4],[1,2]));rows=[]
 for d in designs:
  for p in P:rows.append(dict(design=d,policy=p,metrics=evaluate(d,p,train)))
 # Illustrative targets fixed before search. Componentwise resource Pareto, not dollar costs.
 good=[r for r in rows if r['metrics'][0]>=90 and r['metrics'][1]<=50 and r['metrics'][3]==24]
 def dominates(a,b):return all(x<=y for x,y in zip(a,b)) and a!=b
 front=[r for r in good if not any(dominates(q['design'],r['design']) for q in good)]
 # Include FCFS-only frontier, fixed reference, and best policy per reference.
 fc=[r for r in good if r['policy']=='fcfs'];ff=[r for r in fc if not any(dominates(q['design'],r['design']) for q in fc)]
 ref=(8,4,2,2);selected={ (tuple(r['design']),r['policy']) for r in front+ff};selected.update((ref,p) for p in P)
 checks=[dict(design=d,policy=p,held=evaluate(d,p,held),shift=evaluate(d,p,shift)) for d,p in sorted(selected)]
 out=dict(targets={'on_time_pct':90,'turnaround_max':50,'all_complete':24},screen_scenarios=40,holdout_scenarios=200,shift_scenarios=200,screen_runs=len(rows)*40,validation_runs=len(checks)*400,rows=rows,front=front,fcfs_front=ff,checks=checks)
 Path(__file__).with_name('aerocivic_round8f_results.json').write_text(json.dumps(out,indent=2));print('good',len(good),'front',len(front),'fcfs',len(ff),'runs',out['screen_runs'],out['validation_runs']);print(json.dumps(checks))
if __name__=='__main__':main()
