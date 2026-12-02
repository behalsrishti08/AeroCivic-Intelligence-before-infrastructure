"""Charging-order policies added in the PRODUCT (Batch A, 2026-11-30). They are causal (they see only the State every other policy sees) and do not modify the validated engine (sim.py).
They were NOT part of the Round 6-7 validation; they are checked by product tests only (tests/test_adapt.py): no conservation, storage or power violations, never more chargers than the engine's own slot rule, deterministic.
Round 8D-8E studied related rules in a DIFFERENT model (500 kW slots, per-aircraft deadlines, no pads); those results are not evidence for these implementations."""
from __future__ import annotations
from . import sim as E

def _laxity(s, j): return j.deadline - s.t - j.remaining / E.CHARGER_KW * 60.0

class ShortestRemaining(E.Policy):
    """Serve the aircraft that need the least remaining energy first (ties: earlier deadline, earlier arrival). Full power, whole chargers, storage used greedily (same as FCFS)."""
    name = "shortest_remaining"
    def decide(self, s):
        order = sorted(s.jobs, key=lambda j: (j.remaining, j.deadline, j.arrival, j.idx)); k = E._slots(s, s.battery_max_kw)
        return {j.idx: E.CHARGER_KW for j in order[:k]}

class Hybrid(E.Policy):
    """Deadline-first while any aircraft is within `urgent_steps` time steps of having no slack left; otherwise shortest remaining energy first, which clears aircraft (and pads) quickly."""
    name = "hybrid"
    def __init__(self, urgent_steps: int = 2): self.urgent_steps = urgent_steps
    def decide(self, s):
        urgent = any(_laxity(s, j) <= self.urgent_steps * s.dt for j in s.jobs)
        key = (lambda j: (j.deadline, j.arrival, j.idx)) if urgent else (lambda j: (j.remaining, j.deadline, j.arrival, j.idx))
        order = sorted(s.jobs, key=key); k = E._slots(s, s.battery_max_kw)
        return {j.idx: E.CHARGER_KW for j in order[:k]}

POLICY_TEXT = {"fcfs": "first come, first served", "least_laxity": "least slack first", "earliest_deadline": "earliest deadline first", "adaptive_share": "adaptive power sharing",
               "edf_fractional": "earliest deadline, shared power", "just_in_time": "just in time", "shortest_remaining": "shortest remaining charge first",
               "hybrid": "deadline-first when urgent, otherwise shortest remaining"}
PRODUCT_ONLY = ("shortest_remaining", "hybrid")
