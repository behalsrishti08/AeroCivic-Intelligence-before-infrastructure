import random,json,statistics,collections
from pathlib import Path
# Five-minute steps, 500 kW chargers, 250 kWh per aircraft, ideal storage.
# Action: maximum number of additional 500 kW slots supplied by battery (0..4).
def episode(seed,policy,q=None,train=False,eps=0, rng=None,shift=False):
 r=random.Random(seed); rng=rng or r
 interval=r.choice([3,4,5,6,7] if shift else [4,5,6]); start=r.choice([15,30,45]); duration=r.choice([45,90,150,180] if shift else [60,120]); grid=r.choice([2,4,6]); low=r.choice([0,1,2,4]); low=min(low,grid); lost=r.choice([0,1,2]); n=r.choice([6,8]); soc=initial=r.choice([12,24,48]); arrivals=sorted(max(0,i*interval+r.choice([-5,0,5])) for i in range(24)); pending=[]; active=[]; i=done=0; waits=[]; completion=[]; prev=None; reward=0; energy=0
 for t in range(0,480,5):
  while i<24 and arrivals[i]<=t: pending.append(arrivals[i]);i+=1
  outage=start<=t<start+duration; cap=low if outage else grid; available=n-(lost if outage else 0)
  maxa=min(4,soc,max(0,available-cap),max(0,len(active)+len(pending)-cap)) if outage else 0
  state=(min(3,len(pending)//3),min(3,len(active)//2),min(3,soc//12),cap,min(3,max(0,t-start)//30) if outage else 0,maxa)
  if policy=='rl':
   vals=q.setdefault(state,[0.]*5) if train else q.get(state,[0.]*5)
   a=rng.randrange(maxa+1) if train and rng.random()<eps else max(range(maxa+1),key=lambda x:vals[x])
   if train and prev is not None:
    s,b=prev;q[s][b]+=.15*(reward+.98*max(vals[:maxa+1])-q[s][b])
  elif policy=='immediate': a=maxa
  elif policy=='conserve': a=min(1,maxa)
  elif policy=='queue_aware': a=maxa if len(pending)>=4 or (pending and t-pending[0]>=20) else min(1,maxa)
  else: a=0
  slots=min(available,cap+a)
  while pending and len(active)<slots:
   ar=pending.pop(0);waits.append(t-ar);active.append([6,ar])
  served=min(slots,len(active)); used=max(0,served-cap); assert used<=soc and used<=4 and served<=available
  soc-=used;energy+=served
  for j in range(served):active[j][0]-=1
  completed=[x for x in active if x[0]==0];done+=len(completed);completion.extend(t+5-x[1] for x in completed);active=[x for x in active if x[0]>0]
  reward=-(len(pending)+.3*len(active))-.03*used;prev=(state,a)
  if done==24:break
 if train and prev is not None:
  s,b=prev;q[s][b]+=.15*(reward-q[s][b])
 assert energy==sum(6-x[0] for x in active)+done*6 and soc>=0
 return dict(wait=max(waits,default=480),mean_wait=sum(waits)/24,finish=t+5,done=done,used=initial-soc,passed=done==24 and max(waits,default=480)<=45 and t+5<=240,turnaround=sum(completion)/24)
def main():
 policies=['none','immediate','conserve','queue_aware']; models=[]
 for k in range(3):
  q={};rng=random.Random(100+k)
  for j in range(4000):episode(rng.randrange(100000), 'rl',q,True,max(.05,.5*(1-j/4000)),rng)
  models.append(q)
 out={}
 for label,shift,base in [('holdout',False,200000),('shifted',True,300000)]:
  rows={p:[episode(s,p,shift=shift) for s in range(base,base+500)] for p in policies}
  for k,q in enumerate(models):rows['rl_'+str(k)]=[episode(s,'rl',q,shift=shift) for s in range(base,base+500)]
  out[label]={p:dict(pass_count=sum(x['passed'] for x in a),mean_max_wait=statistics.mean(x['wait'] for x in a),worst_wait=max(x['wait'] for x in a),mean_wait=statistics.mean(x['mean_wait'] for x in a),mean_finish=statistics.mean(x['finish'] for x in a),mean_done=statistics.mean(x['done'] for x in a),mean_storage_kwh=statistics.mean(x['used'] for x in a)*500/12) for p,a in rows.items()}
  out[label]['paired_rl_vs_immediate']=[dict(wins=sum(a['wait']<b['wait'] for a,b in zip(rows['rl_'+str(k)],rows['immediate'])),losses=sum(a['wait']>b['wait'] for a,b in zip(rows['rl_'+str(k)],rows['immediate']))) for k in range(3)]
 out['training_episodes']=12000;out['evaluation_episodes']=7000;out['q_states']=[len(q) for q in models]
 Path(__file__).with_name('aerocivic_round8_results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
