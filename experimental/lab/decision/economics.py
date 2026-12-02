"""Deterministic scenario economics; USD, kWh, kW. No external dependencies."""
from dataclasses import dataclass
from math import isfinite, ceil


def nonnegative(name, x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x) or x < 0:
        raise ValueError(f'{name} must be a finite nonnegative number')
    return x


def count(name, x, minimum=0):
    if type(x) is not int or x < minimum:
        raise ValueError(f'{name} must be an integer >= {minimum}')
    return x


def energy_cost(energy_kwh, price_per_kwh, *, basis, efficiency=None):
    """Convert energy to cost; never apply charging losses to grid-side energy."""
    nonnegative('energy', energy_kwh); nonnegative('price', price_per_kwh)
    if basis == 'battery':
        if efficiency is None or not 0 < nonnegative('efficiency', efficiency) <= 1:
            raise ValueError('battery energy requires efficiency in (0,1]')
        grid = energy_kwh / efficiency
    elif basis == 'grid' and efficiency is None:
        grid = energy_kwh
    else:
        raise ValueError('use grid basis without efficiency, or battery basis with efficiency')
    return {'grid_kwh': grid, 'energy_cost_usd': grid * price_per_kwh}


def demand_charge(billed_peak_kw, rate_per_kw):
    """Inputs must already follow the tariff billing interval and rules."""
    return nonnegative('billed peak', billed_peak_kw) * nonnegative('demand rate', rate_per_kw)


def lifecycle_cost(capex, annual_opex, discount_rate):
    """End-of-year cash flows, common dollar basis; no residual value assumed."""
    nonnegative('capex', capex); nonnegative('discount rate', discount_rate)
    flows = tuple(annual_opex)
    if not flows: raise ValueError('at least one annual cash flow required')
    return capex + sum(nonnegative('opex', v)/(1+discount_rate)**t for t,v in enumerate(flows,1))


@dataclass(frozen=True)
class Alternative:
    name: str
    comparison_id: str  # same service target, scenario set, cost scope and horizon
    cost_usd: float
    passed: int
    tested: int
    constraints_met: bool  # all other required gates; supplied by validated adapter

    def __post_init__(self):
        if not self.name or not self.comparison_id: raise ValueError('identifiers required')
        nonnegative('cost', self.cost_usd)
        count('passed', self.passed); count('tested', self.tested, 1)
        if self.passed > self.tested or type(self.constraints_met) is not bool:
            raise ValueError('invalid test evidence')

    @property
    def sufficient(self):
        return self.constraints_met and self.passed == self.tested


def comparable(items):
    if not items: raise ValueError('alternatives required')
    if len({(a.comparison_id,a.tested) for a in items}) != 1:
        raise ValueError('unmatched comparison scope')
    if len({a.name for a in items}) != len(items): raise ValueError('duplicate names')


def pareto_frontier(alternatives):
    """Exploratory frontier, stratified by other constraint gates; not approval."""
    items = tuple(alternatives); comparable(items)
    return [a for a in items if not any(
        b.constraints_met == a.constraints_met and b.cost_usd <= a.cost_usd and b.passed >= a.passed
        and (b.cost_usd < a.cost_usd or b.passed > a.passed) for b in items)]


def affordability(annual_cost, revenue_flights, seats, paying_passengers, ground_cost, budget):
    """Annual cost includes repositioning and all declared cost categories."""
    for name,v in [('annual cost',annual_cost),('ground cost',ground_cost),('budget',budget)]: nonnegative(name,v)
    count('revenue flights',revenue_flights); count('seats',seats,1); count('paying passengers',paying_passengers)
    capacity = revenue_flights*seats
    if paying_passengers > capacity: raise ValueError('passengers exceed capacity')
    available = budget-ground_cost
    required = (0 if annual_cost == 0 else ceil(annual_cost/available)) if available > 0 else (0 if available == 0 and annual_cost == 0 else None)
    fare = annual_cost/paying_passengers if paying_passengers else None
    journey = fare+ground_cost if fare is not None else None
    return {'fare_usd':fare,'journey_usd':journey,'budget_gap_usd':max(0,journey-budget) if journey is not None else None,
            'occupancy':paying_passengers/capacity if capacity else None,'required_annual_passengers':required,
            'budget_possible_at_capacity':capacity>0 and required is not None and required<=capacity}


def intelligence_value(equipment, intelligent):
    comparable((equipment,intelligent))
    if not (equipment.sufficient and intelligent.sufficient):
        return {'status':'insufficient_test_evidence','lifecycle_difference_usd':None,'roi':None}
    delta=equipment.cost_usd-intelligent.cost_usd
    return {'status':'conditional_on_tested_requirements','lifecycle_difference_usd':delta,
            'roi':delta/intelligent.cost_usd if intelligent.cost_usd else None}
