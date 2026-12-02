import itertools,json,random
from pathlib import Path
from aerocivic_round3 import simulate
# Fixed test envelope; no probabilistic interpretation.
conditions=list(itertools.product([4,5,6],[.25,.5,.75],[60,120],[0,1,2]))
train=range(10); holdout=range(100,120)
space=list(itertools.product(range(6,11),[3,4,5,6,7,8],[0,1,2,3,4]))
cache={}
def evaluate(d,seeds):
    rows=[]
    for c in conditions:
        runs=[simulate(*d,*c,s) for s in seeds]
        rows.append(dict(condition=c,passes=sum(r['pass'] for r in runs),worst_wait=max(r['wait'] for r in runs),worst_finish=max(r['finish'] for r in runs)))
    return dict(design=d,passed=sum(r['passes'] for r in rows),total=len(conditions)*len(seeds),robust=sum(r['passes']==len(seeds) for r in rows),worst_wait=max(r['worst_wait'] for r in rows),worst_finish=max(r['worst_finish'] for r in rows),failures=[r for r in rows if r['passes']<len(seeds)])
def get(d):
    if d not in cache: cache[d]=evaluate(d,train)
    return cache[d]
def score(r): return (r['robust'],r['passed'],-r['worst_wait'],-r['worst_finish'])
def main():
    start=(7,4,2); current=start; path=[get(current)]
    # Local repair: change one resource by one step, select best observed performance.
    while path[-1]['robust']<len(conditions):
        neighbors=[d for d in space if sum(abs(a-b) for a,b in zip(d,current))==1]
        best=max((get(d) for d in neighbors),key=score)
        if score(best)<=score(path[-1]): break
        current=tuple(best['design']); path.append(best)
    # Exhaustive audit prevents local search from being mistaken for global optimality.
    rows=[get(d) for d in space]; feasible=[r for r in rows if r['robust']==len(conditions)]
    frontier=[r for r in feasible if not any(all(a<=b for a,b in zip(q['design'],r['design'])) and q['design']!=r['design'] for q in feasible)]
    validation=[evaluate(tuple(r['design']),holdout) for r in frontier]
    out=dict(conditions=conditions,train_seeds=list(train),holdout_seeds=list(holdout),path=path,rows=rows,frontier=frontier,holdout=validation,train_runs=len(rows)*len(conditions)*len(train),holdout_runs=len(validation)*len(conditions)*len(holdout))
    Path(__file__).with_name('aerocivic_round4_results.json').write_text(json.dumps(out,indent=2))
    for k,rr in [('path',path),('frontier',frontier),('holdout',validation)]:
        print(k,[(r['design'],r['robust'],r['passed'],r['worst_wait'],r['worst_finish']) for r in rr])
    print('feasible',len(feasible),'runs',out['train_runs'],out['holdout_runs']); print('start failures',path[0]['failures'][:3])
if __name__=='__main__':main()
