"""Preliminary regional mobility scenario analysis; no routing or demand prediction."""
from dataclasses import dataclass
from math import isfinite


def number(x, name):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x) or x < 0:
        raise ValueError(f'{name} must be finite and nonnegative')
    return float(x)

@dataclass(frozen=True)
class Journey:
    name: str
    od_id: str
    scenario_id: str
    access: float
    wait: float
    ride: float
    transfer: float
    egress: float
    fare: float
    connection_cost: float
    available: bool | None = None

    def metrics(self, value_of_time):
        t = sum(number(getattr(self,k), k) for k in ('access','wait','ride','transfer','egress'))
        cost = number(self.fare,'fare') + number(self.connection_cost,'connection_cost')
        return {'minutes':t,'cost_usd':cost,'generalized_cost_usd':cost+t/60*number(value_of_time,'value_of_time')}


def crossover(ground_mph, air_mph, extra_overhead_minutes, air_distance_ratio=1):
    g,a,h,r = [number(x,'crossover input') for x in (ground_mph,air_mph,extra_overhead_minutes,air_distance_ratio)]
    if not g or not a or not r: raise ValueError('speeds and distance ratio must be positive')
    gain = 60*(1/g-r/a)
    return None if gain <= 0 else h/gain


def accessibility(population, households, no_vehicle_households, median_income=None):
    p,h,n = [number(x,'count') for x in (population,households,no_vehicle_households)]
    if any(x != int(x) for x in (p,h,n)) or n>h: raise ValueError('invalid counts')
    return {'population':int(p),'households':int(h),'no_vehicle_households':int(n),
            'no_vehicle_share':n/h if h else None,
            'median_household_income_usd':None if median_income is None else number(median_income,'income'),
            'interpretation':'descriptive estimates, not passenger demand'}


def compare(journeys, value_of_time):
    journeys=list(journeys)
    if not journeys: raise ValueError('no alternatives')
    if len({(j.od_id,j.scenario_id) for j in journeys})!=1 or not journeys[0].od_id or not journeys[0].scenario_id: raise ValueError('unmatched journeys')
    if len({j.name for j in journeys})!=len(journeys): raise ValueError('duplicate names')
    rows=[dict(name=j.name,available=j.available,**j.metrics(value_of_time)) for j in journeys]
    eligible=[r for r in rows if r['available'] is True]
    for r in rows:
        r['pareto']=None if r['available'] is not True else not any(q['minutes']<=r['minutes'] and q['cost_usd']<=r['cost_usd'] and (q['minutes']<r['minutes'] or q['cost_usd']<r['cost_usd']) for q in eligible)
    return rows

REQUIRED=('observed_mobility_gap','representative_demand','ground_alternatives','air_feasibility','affordability')
def need_assessment(evidence):
    """Caller supplies independently reviewed tri-state findings, not raw citation presence."""
    if any(v is not True and v is not False and v is not None for v in evidence.values()): raise ValueError('expected tri-state findings')
    missing=[k for k in REQUIRED if evidence.get(k) is None]
    gaps=[k for k in REQUIRED if evidence.get(k) is False]
    return {'status':'identified_gaps' if gaps else 'insufficient_evidence' if missing else 'further_study_supported', 'missing':missing,'gaps':gaps,'approval':False}
