"""R9.8 candidate formulas (F-ids from REQUIREMENTS.md) as small, unit-stated, validated functions. Reuses the vendored decision package where it already has the formula
(F001 energy_cost, F008 Journey.metrics, F009 lifecycle_cost); the rest are one-line definitions. Pure arithmetic: no data, no model. Tests: tests/test_at_fixtures.py (independent oracles)."""
from __future__ import annotations
from math import isfinite
from .decision import economics as ECO

def _n(x, name, positive=False):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not isfinite(x) or x < 0 or (positive and x == 0): raise ValueError(f"{name} must be a finite {'positive' if positive else 'nonnegative'} number")
    return float(x)

def grid_energy_kwh(battery_kwh, efficiency):                       # F001 Egrid = Ebattery / eta
    return ECO.energy_cost(_n(battery_kwh, "battery energy"), 0.0, basis="battery", efficiency=efficiency)["grid_kwh"]
def charge_minutes(battery_kwh, efficiency, input_kw):                # F002 minutes = 60 * Ebattery / (eta * Pinput)
    e = _n(efficiency, "efficiency", True)
    if e > 1: raise ValueError("efficiency must be in (0, 1]")
    return 60.0 * _n(battery_kwh, "battery energy") / (e * _n(input_kw, "input power", True))
def power_balance(chargers, kw_each, grid_kw, storage_kw=0.0):          # F003 charging <= grid + storage discharge; equal share when overloaded
    n = int(_n(chargers, "chargers", True)); d = n * _n(kw_each, "charger power"); a = _n(grid_kw, "grid capacity") + _n(storage_kw, "storage power")
    return dict(demand_kw=d, available_kw=a, overload_kw=max(0.0, d - a), equal_share_kw=min(kw_each, a / n))
def energy_per_passenger_km(kwh, passengers, km, reposition_kwh=0.0):  # F004 including the stated repositioning boundary
    return (_n(kwh, "energy") + _n(reposition_kwh, "repositioning energy")) / (_n(passengers, "passengers", True) * _n(km, "distance", True))
def emissions_kg(kwh, kg_per_kwh):                                     # F005
    return _n(kwh, "energy") * _n(kg_per_kwh, "emissions factor")
def lifecycle_usd(capex, annual_opex, discount_rate):                  # F009 (no residual value: the package assumes none)
    return ECO.lifecycle_cost(capex, list(annual_opex), discount_rate)
def break_even_units(fixed, price, variable):                          # F010 fixed / (price - variable) only with a positive margin; otherwise no finite break-even
    m = _n(price, "price") - _n(variable, "variable cost"); f = _n(fixed, "fixed cost")
    return None if m <= 0 else f / m
def linear_crossover(a0, a_slope, b0, b_slope):                        # where a0 + a*x = b0 + b*x; None if parallel
    return None if a_slope == b_slope else (b0 - a0) / (a_slope - b_slope)
def pass_fraction(passed, runs):                                       # F020
    if type(passed) is not int or type(runs) is not int or runs < 1 or not 0 <= passed <= runs: raise ValueError("passed and runs must be integers with 0 <= passed <= runs, runs >= 1")
    return passed / runs
def storage_state(capacity_kwh, initial_kwh, stored_kwh, consumed_kwh):  # energy conservation in storage
    c = _n(capacity_kwh, "capacity", True); e = _n(initial_kwh, "initial") + _n(stored_kwh, "stored") - _n(consumed_kwh, "consumed")
    if e < 0 or e > c: raise ValueError("energy balance outside 0..capacity: inputs are inconsistent")
    return dict(energy_kwh=e, soc=e / c)
def energy_shortfall_kwh(needed_kwh, battery_side_kw, minutes):        # needed minus what the battery-side power can deliver in the time
    return max(0.0, _n(needed_kwh, "needed energy") - _n(battery_side_kw, "power") * _n(minutes, "minutes") / 60.0)
def bottleneck(capacities):                                            # F012 minimum sequential capacity
    c = [_n(x, "capacity") for x in capacities]
    if not c: raise ValueError("capacities required")
    return min(c)
def flow_imbalance(inflow, outflows):                                  # F013 inflow minus total outflow (0 = balanced)
    return _n(inflow, "inflow") - sum(_n(x, "outflow") for x in outflows)
def staffing_gap(required, available):
    return max(0, int(_n(required, "required")) - int(_n(available, "available")))
def connection_made(arrive_min, depart_min, minimum_connection_min):   # F018 single connection
    return _n(depart_min, "departure") - _n(arrive_min, "arrival") >= _n(minimum_connection_min, "minimum connection")
