import random, statistics as st, json
from pathlib import Path
# Two outages, ideal storage, 5 minute slots, causal policies.
def run(seed, policy, q=None, rng=None, eps=0, weight=0, shift=False):
 r=random.Random(seed); arrivals=sorted(max(0,i*r.choice([4,5,6])+r.randint(-3,3)) for i in range(24)); grid=r.choice([4,6]); n=8; soc=initial=r.choice([24,48,72]); first=r.choice([15,25]); second=r.choice([65,85,105] if not shift else [55,95,125]); d1=r.choice([20,30]); d2=r.choice([35,50] if not shift else [25,65]); low1=r.choice([1,2]); low2=r.choice([0,1]); pending=[]; active=[]; done=0;i=0; waits=[]; totalflow=0; prev=None; reward=0; energy=0
 for t in range(0,480,5):
  phase=1 if first<=t<first+d1 else 2 if second<=t<second+d2 else 0
  cap=low1 if phase==1 else low2 if phase==2 else grid
  while i<24 and arrivals[i]<=t:pending.append(arrivals[i]);i+=1
  maxa=min(4,soc,max(0,min(n,len(active)+len(pending))-cap)) if phase else 0
  state=(phase,min(4,len(pending)//2),min(4,len(active)//2),min(4,soc//12),cap,maxa,min(3,t//40))
  if policy=='rl':
   vals=q.setdefault(state,[0.]*5) if rng else q.get(state,[0.]*5)
   a=rng.randrange(maxa+1) if rng and rng.random()<eps else max(range(maxa+1),key=lambda x:vals[x])
   if rng and prev:
    s,b=prev;q[s][b]+=.18*(reward+.99*max(vals[:maxa+1])-q[s][b])
  elif policy=='immediate':a=maxa
  elif policy=='reserve':a=min(maxa,max(0,soc-initial//2)) if phase==1 else maxa
  elif policy=='queue':a=maxa if len(pending)>=4 or (pending and t-pending[0]>=20) else min(1,maxa)
  else:a=0
  slots=min(n,cap+a)
  while pending and len(active)<slots:
   ar=pending.pop(0);waits.append(t-ar);active.append([6,ar])
  served=min(slots,len(active)); used=max(0,served-cap);assert used<=soc and used<=4 and served<=n
  soc-=used;energy+=served
  totalflow+=5*(len(pending)+len(active))
  for j in range(served):active[j][0]-=1
  done+=sum(x[0]==0 for x in active);active=[x for x in active if x[0]>0]
  reward=-(len(pending)+len(active))-weight*used;prev=(state,a)
  if done==24:break
 if rng and prev:
  s,b=prev;q[s][b]+=.18*(reward-20*(24-done)-q[s][b])
 assert energy==done*6+sum(6-x[0] for x in active) and soc>=0
 return (max(waits+[480-ar for ar in pending]+[0]),totalflow/24,done,initial-soc,done==24 and max(waits,default=480)<=45 and t+5<=240)
def main():
 models={}
 for w in [0,.1,1]:
  for k in range(3):
   q={};rng=random.Random(800+k)
   for j in range(2500):run(rng.randrange(100000),'rl',q,rng,max(.05,.5*(1-j/2500)),w)
   models[f'RL {w} seed {k}']=q
 out={'training':22500,'evaluation':13000,'results':{}}
 for label,shift,base in [('holdout',False,400000),('shifted',True,500000)]:
  rows={p:[run(s,p,shift=shift) for s in range(base,base+500)] for p in ['none','immediate','reserve','queue']}
  rows.update({p:[run(s,'rl',q,shift=shift) for s in range(base,base+500)] for p,q in models.items()})
  out['results'][label]={p:dict(wait=st.mean(x[0] for x in a),flow=st.mean(x[1] for x in a),done=st.mean(x[2] for x in a),battery_kwh=st.mean(x[3] for x in a)*500/12,passes=sum(x[4] for x in a)) for p,a in rows.items()}
 Path(__file__).with_name('aerocivic_round8b_results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
