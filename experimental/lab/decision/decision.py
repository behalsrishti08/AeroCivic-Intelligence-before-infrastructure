"""Bounded decision adapter; no simulator or model calls."""
from dataclasses import dataclass, replace
from math import isfinite
try:   # vendored into experimental/lab/decision (package import); the fallback keeps the original standalone layout working
    from .economics import Alternative, comparable, nonnegative
    from .regional import Journey, compare
except ImportError:
    from economics import Alternative, comparable, nonnegative
    from regional import Journey, compare

@dataclass(frozen=True)
class Candidate:
    result: Alternative
    engineering_ok: bool | None
    evidence_ok: bool | None
    capex: float
    def __post_init__(self):
        nonnegative('capex', self.capex)
        for v in (self.engineering_ok,self.evidence_ok):
            if v is not True and v is not False and v is not None: raise ValueError('tri-state gate required')

def minimum_infrastructure(candidates, budget):
    nonnegative('budget',budget)
    candidates=list(candidates); comparable([c.result for c in candidates])
    eligible=[]; rejected={}
    for c in candidates:
        reasons=[]
        if not c.result.sufficient: reasons.append('operational sufficiency not established')
        if c.engineering_ok is not True: reasons.append('engineering gate not met')
        if c.evidence_ok is not True: reasons.append('evidence gate not met')
        if c.capex>budget: reasons.append('capital budget exceeded')
        if reasons: rejected[c.result.name]=reasons
        else: eligible.append(c.result)
    best=min((a.cost_usd for a in eligible),default=None)
    return {'status':'eligible_tested_candidates' if eligible else 'no_eligible_tested_candidate','lowest_cost_usd':best,'winners':sorted(a.name for a in eligible if a.cost_usd==best),'rejected':rejected}

def what_if_journey(baseline, changes, value_of_time):
    allowed={'access','wait','ride','transfer','egress','fare','connection_cost'}
    if not set(changes)<=allowed: raise ValueError('unsupported scenario change')
    revised=replace(baseline,**changes)
    before=baseline.metrics(value_of_time); after=revised.metrics(value_of_time)
    return {'scenario_id':baseline.scenario_id,'od_id':baseline.od_id,'changes':dict(changes),'baseline':before,'modified':after,'delta':{k:after[k]-before[k] for k in before},'availability':baseline.available,'conditional':True}

def reversal(ground,air,value_of_time):
    rows=compare([ground,air],value_of_time)
    g,a=rows
    dt=(g['minutes']-a['minutes'])/60; dc=a['cost_usd']-g['cost_usd']
    threshold=dc/dt if dt else None
    eligible=g['available'] is True and a['available'] is True
    difference=a['generalized_cost_usd']-g['generalized_cost_usd']
    return {'status':'conditional_comparison' if eligible else 'availability_unverified_or_unavailable','equal_cost_value_of_time':threshold if threshold is not None and threshold>=0 else None,'equal_cost_air_journey_usd':g['cost_usd']+dt*value_of_time,'preference':('tie' if abs(difference)<1e-9 else 'ground' if difference>0 else 'air') if eligible else None,'air_favored_above_threshold':dt>0 if threshold is not None and threshold>=0 else None,'generalized_cost_difference_usd':difference,'equal_for_all_values_of_time':dt==0 and dc==0}
