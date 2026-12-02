import random,json,statistics as st
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import lil_matrix
from aerocivic_round8b import run
# Optimistic fluid relaxation: preemptible charging, fractional aircraft, perfect foresight.
def bound(seed,shift):
 r=random.Random(seed); arr=sorted(max(0,i*r.choice([4,5,6])+r.randint(-3,3)) for i in range(24)); grid=r.choice([4,6]); soc=r.choice([24,48,72]); first=r.choice([15,25]); second=r.choice([65,85,105] if not shift else [55,95,125]); d1=r.choice([20,30]); d2=r.choice([35,50] if not shift else [25,65]); low1=r.choice([1,2]); low2=r.choice([0,1]); T=96
 cap=[low1 if first<=t<first+d1 else low2 if second<=t<second+d2 else grid for t in range(0,480,5)]
 # x aircraft-slot service fractions, b battery slots. Minimize energy-weighted flow lower bound.
 N=24*T+T; c=np.zeros(N); bounds=[]
 for i,a in enumerate(arr):
  for k in range(T):
   c[i*T+k]=(5*(k+1)-a)/6/24; bounds.append((0,1 if 5*k>=a else 0))
 for k in range(T):bounds.append((0,4 if cap[k]!=grid else 0))
 A=lil_matrix((2*T+1,N)); rhs=[]
 for k in range(T):
  A[k,k:24*T:T]=1; A[k,24*T+k]=-1;rhs.append(cap[k])
 for k in range(T):A[T+k,k:24*T:T]=1;rhs.append(8)
 A[-1,24*T:]=1;rhs.append(soc)
 E=lil_matrix((24,N))
 for i in range(24):E[i,i*T:(i+1)*T]=1
 res=linprog(c,A_ub=A.tocsr(),b_ub=rhs,A_eq=E.tocsr(),b_eq=np.full(24,6),bounds=bounds,method='highs'); assert res.success
 # Actual flow metric in 8B counts from rounded arrival, subtract arrival rounding and service completion offset for valid comparison.
 # Each aircraft completion time >= mean of six service-slot end times + 12.5 min for unit rate.
 correction=12.5-st.mean(((-a)%5) for a in arr)
 return float(res.fun+correction)
def main():
 out={}
 for label,shift,base in [('holdout',False,400000),('shifted',True,500000)]:
  rows=[]
  for s in range(base,base+100):
   b=bound(s,shift); p={k:run(s,k,shift=shift)[1] for k in ['immediate','reserve','queue']}; assert b<=min(p.values())+1e-6,(b,p);rows.append(dict(seed=s,lower_bound=b,**p))
  out[label]={'n':len(rows),'means':{k:st.mean(x[k] for x in rows) for k in ['lower_bound','immediate','reserve','queue']},'rows':rows}
 Path(__file__).with_name('aerocivic_round8c_results.json').write_text(json.dumps(out,indent=2));print({k:v['means'] for k,v in out.items()})
if __name__=='__main__':main()
