"""Affordability reading of a plain-language question (e.g. "a one way air taxi at $30 versus cabs at $100-150 round trip"). PURE and deterministic: fares come ONLY from the
question's own text; everything else is a labelled assumption. Not a fare recommendation, a demand forecast or a statement about real prices."""
import re
from . import decision_bridge as DB

_MONEY = re.compile(r"\$\s*(\d+(?:\.\d+)?)(?:\s*(?:-|–|to)\s*\$?\s*(\d+(?:\.\d+)?))?|(\d+(?:\.\d+)?)(?:\s*(?:-|–|to)\s*(\d+(?:\.\d+)?))?\s*\$", re.I)
_AIR = re.compile(r"air[\s-]?taxi|evtol|air\b|flight|aircraft", re.I)
_CAB = re.compile(r"\bcabs?\b|\buber\b|\blyft\b|ride[\s-]?share|ground taxi|(?<!air )(?<!air-)\btaxis?\b", re.I)
_RT = re.compile(r"round[\s-]?trip|to and fro|return trip|both ways|two[\s-]?way|there and back|to and from", re.I)
_OW = re.compile(r"one[\s-]?way|each way|single trip|per leg", re.I)
TRIGGER = re.compile(r"afford|cheap|expensive|fare|price|how much|cost|students?|cab\b|cabs\b|uber|lyft|\$\s*\d|\d\s*\$", re.I)

def applies(q):
    q = q or ""; return bool(_MONEY.search(q)) and bool(_AIR.search(q)) and bool(_CAB.search(q)) or (bool(_AIR.search(q)) and bool(re.search(r"afford|cheaper|can students", q, re.I)) and bool(_CAB.search(q)))

def _amounts(q):
    out = []
    for m in _MONEY.finditer(q):
        lo = m.group(1) or m.group(3); hi = m.group(2) or m.group(4); lo = float(lo); hi = float(hi) if hi else lo
        if hi < lo: lo, hi = hi, lo
        # nearest keyword decides which option the amount belongs to
        def dist(rx):
            ds = [min(abs(k.start() - m.start()), abs(k.end() - m.end())) for k in rx.finditer(q)]; return min(ds) if ds else 10 ** 6
        da, dc = dist(_AIR), dist(_CAB); who = "air" if da < dc else "cab" if dc < da else None
        win = q[max(0, m.start() - 30): m.end() + 45]; basis = "round_trip" if _RT.search(win) else "one_way" if _OW.search(win) else None
        out.append(dict(who=who, lo=lo, hi=hi, basis=basis, text=m.group(0).strip()))
    return out

def from_question(q, budget_usd=None, value_of_time_usd_per_h=20.0):
    if not applies(q): return None
    am = _amounts(q); air = next((a for a in am if a["who"] == "air"), None); cab = next((a for a in am if a["who"] == "cab"), None)
    if not air or not cab:
        return dict(kind="affordability", status="needs_inputs", headline="To compare, give both fares in your question, for example: air taxi $30 one way versus cabs $100-150 round trip.",
                    found=dict(air=air, cab=cab), determination="No comparison was calculated: a fare was missing, and none is assumed.")
    assumed = []
    ab = air["basis"] or "one_way"; cb = cab["basis"] or "round_trip"
    if air["basis"] is None: assumed.append("air fare treated as one way (your question did not say)")
    if cab["basis"] is None: assumed.append("cab fare treated as round trip (your question did not say)")
    a_rt = (air["lo"] * 2, air["hi"] * 2) if ab == "one_way" else (air["lo"], air["hi"]); c_rt = (cab["lo"] * 2, cab["hi"] * 2) if cb == "one_way" else (cab["lo"], cab["hi"])
    save_lo, save_hi = c_rt[0] - a_rt[1], c_rt[1] - a_rt[0]; pct_lo, pct_hi = 100 * save_lo / c_rt[0], 100 * save_hi / c_rt[1]
    AIR_MIN = dict(access=15, wait=10, ride=15, transfer=0, egress=10); CAB_MIN = dict(access=0, wait=8, ride=40, transfer=0, egress=0)
    one = lambda t: sum(t) / 2.0 / 2.0   # midpoint of the round-trip range, halved to one way
    jr = [dict(name="Cab", kind="ground", fare=round(one(c_rt), 2), connection_cost=0, available=True, **CAB_MIN), dict(name="Air taxi", kind="air", fare=round(one(a_rt), 2), connection_cost=0, available=True, **AIR_MIN)]
    cmp = DB.mobility(dict(input_class="user_assumption", budget_usd=budget_usd if budget_usd is not None else max(c_rt[1], a_rt[1]), value_of_time_usd_per_h=value_of_time_usd_per_h, journeys=jr))
    assumed += ["door-to-door minutes are ASSUMED (air taxi 50 min incl. access, wait, egress; cab 48 min), not measured", f"value of time ${value_of_time_usd_per_h:g}/h is assumed",
                "no student budget was stated, so affordability against a budget is not evaluated", "no vertiport, route or fare approval is implied; fares are the ones in your question"]
    f = lambda r: f"${r[0]:g}" if r[0] == r[1] else f"${r[0]:g}-{r[1]:g}"
    cheaper = save_hi > 0 and save_lo > 0
    head = (f"On the fares you gave, an air taxi round trip ({f(a_rt)}) costs about ${save_lo:g} to ${save_hi:g} less than a cab round trip ({f(c_rt)}), roughly {pct_lo:.0f}% to {pct_hi:.0f}% cheaper."
            if cheaper else f"On the fares you gave, the air taxi round trip ({f(a_rt)}) is not clearly cheaper than a cab round trip ({f(c_rt)}); the difference ranges from ${save_lo:g} to ${save_hi:g}.")
    return dict(kind="affordability", status="calculated", headline=head, air_round_trip=a_rt, cab_round_trip=c_rt, savings_round_trip_usd=[round(save_lo, 2), round(save_hi, 2)], savings_pct=[round(pct_lo), round(pct_hi)],
                comparison=cmp, from_question=[dict(who=a["who"], text=a["text"], basis=a["basis"]) for a in am], assumed=assumed,
                determination="Arithmetic on the fares in your question plus labelled assumptions. Not a fare recommendation, demand forecast, price quote or approval.")
