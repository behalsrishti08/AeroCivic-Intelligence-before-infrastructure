import random,json,statistics as st
from pathlib import Path
# Five-minute slots, 500 kW per aircraft; preemptible service, no switching cost.
def run(seed,policy,q=None,rng=None,eps=0,shift=False):
 r=random.Random(seed); n=24; jobs=[]; a=0
 for i in range(n):
  a+=r.choice([0,1,2] if not shift else [0,0,1,3]); e=r.choice([3,4,6,8,9] if not shift else [3,5,8,10]); d=a+e+r.choice([3,6,10,15]);jobs.append((a,e,d))
 grid=r.choice([4,6]); soc=initial=r.choice([24,48,72]); first=r.choice([3,5]); second=r.choice([13,17,21]); dur=r.choice([7,10] if not shift else [5,13]); low=r.choice([0,1,2]); rem=[j[1] for j in jobs]; finish=[None]*n; prev=None; reward=0; used_total=0; served_total=0
 for t in range(96):
  phase=1 if first<=t<first+5 else 2 if second<=t<second+dur else 0; cap=low if phase else grid
  avail=[i for i,j in enumerate(jobs) if j[0]<=t and rem[i]>0]; maxb=min(4,soc,max(0,min(8,len(avail))-cap)) if phase else 0
  state=(phase,min(4,len(avail)//3),min(3,sum(jobs[i][2]-t-rem[i]<=2 for i in avail)),min(3,soc//18),cap,maxb)
  # actions: FCFS, EDF, least laxity, shortest remaining; full or half battery dispatch
  if policy=='rl':
   vals=q.setdefault(state,[0.]*8) if rng else q.get(state,[0.]*8)
   act=rng.randrange(8) if rng and rng.random()<eps else max(range(8),key=lambda x:vals[x])
   if rng and prev:
    s,b=prev;q[s][b]+=.15*(reward+.98*max(vals)-q[s][b])
  else:act={'fcfs':0,'edf':1,'laxity':2,'shortest':3,'reserve_laxity':6}[policy]
  mode=act%4; b=maxb if act<4 else (maxb//2 if phase==1 else maxb)
  key=lambda i: [(jobs[i][0],i),(jobs[i][2],i),(jobs[i][2]-t-rem[i],i),(rem[i],jobs[i][2],i)][mode]
  selected=sorted(avail,key=key)[:min(8,cap+b)]; used=max(0,len(selected)-cap); assert used<=soc and used<=4 and len(selected)<=8
  soc-=used;used_total+=used;served_total+=len(selected); reward=-.05*len(avail)-sum(jobs[i][2]==t+1 and rem[i]>(1 if i in selected else 0) for i in avail)*5
  for i in selected:
   rem[i]-=1
   if rem[i]==0:finish[i]=t+1
  prev=(state,act)
  if all(x==0 for x in rem):break
 if rng and prev:
  s,b=prev;q[s][b]+=.15*(reward-5*sum(x>0 for x in rem)-q[s][b])
 assert served_total==sum(j[1]-v for j,v in zip(jobs,rem)) and initial-soc==used_total
 f=[x if x is not None else 96 for x in finish];return dict(on_time=sum(x is not None and x<=j[2] for x,j in zip(finish,jobs)),done=sum(x is not None for x in finish),flow=5*st.mean(x-j[0] for x,j in zip(f,jobs)),late=5*st.mean(max(0,x-j[2]) for x,j in zip(f,jobs)),battery=used_total*500/12)
def main():
 models={}
 for k in range(3):
  q={};rng=random.Random(900+k)
  for j in range(3500):run(rng.randrange(100000),'rl',q,rng,max(.05,.5*(1-j/3500)))
  models['rl'+str(k)]=q
 out={'training':10500,'evaluation':8000,'results':{}}
 for label,shift,base in [('holdout',False,600000),('shifted',True,700000)]:
  rows={p:[run(s,p,shift=shift) for s in range(base,base+500)] for p in ['fcfs','edf','laxity','shortest','reserve_laxity']};rows.update({p:[run(s,'rl',q,shift=shift) for s in range(base,base+500)] for p,q in models.items()})
  out['results'][label]={'means':{p:{k:st.mean(x[k] for x in a) for k in a[0]} for p,a in rows.items()},'rows':rows}
 Path(__file__).with_name('aerocivic_round8d_results.json').write_text(json.dumps(out,indent=2));print(json.dumps({k:v['means'] for k,v in out['results'].items()},indent=2))
if __name__=='__main__':main()
