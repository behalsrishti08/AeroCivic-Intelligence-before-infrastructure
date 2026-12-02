import numpy as np, random, json, statistics as st
from pathlib import Path
# Compact neural Q-learning, online TD with target network and replay.
def run(seed,policy,net=None,learn=None,shift=False):
 r=random.Random(seed); jobs=[]; a=0
 for i in range(24):
  a+=r.choice([0,1,2] if not shift else [0,0,1,3]); e=r.choice([3,4,6,8,9] if not shift else [3,5,8,10]); jobs.append((a,e,a+e+r.choice([3,6,10,15])))
 grid=r.choice([4,6]); soc=initial=r.choice([24,48,72]); first=r.choice([3,5]); second=r.choice([13,17,21]); dur=r.choice([7,10] if not shift else [5,13]); low=r.choice([0,1,2]); rem=[j[1] for j in jobs]; finish=[None]*24; prev=None
 for t in range(96):
  phase=1 if first<=t<first+5 else 2 if second<=t<second+dur else 0; cap=low if phase else grid
  av=[i for i,j in enumerate(jobs) if j[0]<=t and rem[i]>0]; mb=min(4,soc,max(0,min(8,len(av))-cap)) if phase else 0
  sl=[jobs[i][2]-t-rem[i] for i in av]; x=np.array([t/96,phase/2,cap/6,soc/72,mb/4,len(av)/24,sum(rem[i] for i in av)/240,sum(v<=2 for v in sl)/24,sum(v<0 for v in sl)/24,min(sl,default=0)/30,sum(sl)/max(1,len(sl))/30, min((rem[i] for i in av),default=0)/10],dtype=np.float32)
  if learn and prev: learn(*prev,x,False)
  if policy=='dqn': act=net(x)
  else: act={'fcfs':0,'edf':1,'laxity':2,'shortest':3,'reserve_laxity':6,'hybrid':1 if any(v<=2 for v in sl) else 3}[policy]
  b=mb if act<4 or phase!=1 else mb//2; mode=act%4
  selected=sorted(av,key=lambda i:[(jobs[i][0],i),(jobs[i][2],i),(jobs[i][2]-t-rem[i],i),(rem[i],jobs[i][2],i)][mode])[:min(8,cap+b)]
  used=max(0,len(selected)-cap); assert used<=soc and used<=4 and len(selected)<=8; soc-=used
  reward=-.02*len(av)-sum(jobs[i][2]==t+1 and rem[i]>(i in selected) for i in av)
  for i in selected:
   rem[i]-=1
   if rem[i]==0:finish[i]=t+1
  prev=(x,act,reward)
  if not any(rem):break
 if learn:learn(*prev,np.zeros(12,dtype=np.float32),True)
 f=[v if v is not None else 96 for v in finish];return [sum(v is not None and v<=j[2] for v,j in zip(finish,jobs))/24*100,5*st.mean(v-j[0] for v,j in zip(f,jobs)),(initial-soc)*500/12,sum(v is not None for v in finish)]
def train(seed,episodes=600):
 rng=np.random.default_rng(seed); w=rng.normal(0,.15,(12,32)).astype('f'); v=rng.normal(0,.1,(32,8)).astype('f'); b=np.zeros(32,'f'); c=np.zeros(8,'f'); target=[z.copy() for z in (w,v,b,c)]; buf=[]; steps=0; eps=.5
 def predict(x):return np.maximum(x@w+b,0)@v+c
 def act(x):return int(rng.integers(8)) if rng.random()<eps else int(predict(x).argmax())
 def learn(x,a,r,y,done):
  nonlocal steps,target
  steps+=1; item=(x,a,r,y,done)
  if len(buf)<10000:buf.append(item)
  else:buf[steps%10000]=item
  if steps%8 or len(buf)<64:return
  X,A,R,Y,D=map(np.array,zip(*(buf[i] for i in rng.integers(len(buf),size=64))))
  tw,tv,tb,tc=target; h=np.maximum(X@w+b,0); q=h@v+c; err=np.clip(q[np.arange(64),A]-(R+.98*(1-D)*np.max(np.maximum(Y@tw+tb,0)@tv+tc,axis=1)),-1,1)/64; g=np.zeros_like(q);g[np.arange(64),A]=err; dh=(g@v.T)*(h>0); w[:]-=.003*(X.T@dh);v[:]-=.003*(h.T@g);b[:]-=.003*dh.sum(0);c[:]-=.003*g.sum(0)
  if steps%400==0:target=[z.copy() for z in (w,v,b,c)]
 for i in range(episodes):
  eps=max(.05,.5*(1-i/episodes));run(int(rng.integers(100000)),'dqn',act,learn)
 return lambda x:int(predict(x).argmax()),[z.tolist() for z in (w,v,b,c)]
if __name__=='__main__':
 models=[train(s) for s in (81,82,83)];out={'training_episodes':1800,'weights':[m[1] for m in models],'results':{}}
 for label,shift,base in [('held',False,810000),('shifted',True,820000)]:
  rows={p:[run(s,p,shift=shift) for s in range(base,base+200)] for p in ['fcfs','edf','laxity','shortest','reserve_laxity','hybrid']};rows.update({f'dqn{i}':[run(s,'dqn',m[0],shift=shift) for s in range(base,base+200)] for i,m in enumerate(models)});out['results'][label]={'rows':rows,'means':{p:np.mean(a,axis=0).tolist() for p,a in rows.items()}}
 out['evaluation_episodes']=3600;Path(__file__).with_name('aerocivic_round8e_results.json').write_text(json.dumps(out));print(json.dumps({k:v['means'] for k,v in out['results'].items()},indent=2))
