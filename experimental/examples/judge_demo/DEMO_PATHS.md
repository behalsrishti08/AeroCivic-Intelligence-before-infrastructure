# Demonstration click sequences (all offline; defaults are the verified fixtures)
Start the server with `STRESS_MAX_SECONDS=60 LAB_STRESS_PER_MIN=30 python3 experimental/lab_server.py --port 8191` (see OFFLINE_FALLBACK.md). Open the app, dismiss any dev banner, press **Judge demo library**. Mission cards open on click. Expected values are what the verified build shows.

## QUICK (about 90 s)
1. **SunTrax missions > ST01 > Investigate mission.** Expect: binding resource Landing pads 1.14/h vs 13.33/h demand; grid 3.6/h; chargers 2.8/h; needs 12 pads, 10 chargers, 3.33 MW; 0 of 90 runs.
2. **ST02 > Investigate mission** (grid 0.6 MW vs baseline 0.9). Expect: grid capacity 3.6 -> 2.4/h; binding stays Landing pads 1.14/h.
3. Say: the obvious fix (more power) does not change what limits throughput.
4. **ST08 > Investigate mission.** Read E1: does charging need to occupy the pad? (hypothesis, untested).

## STANDARD (3-5 min)
1. ST01 baseline. 2. ST02 disruption. 3. **ST03** (add 1 pad / 1 charger / 0.3 MW): +1 pad raises the limit 1.14 -> 2.27/h; charger or power additions leave it 1.14; all far below 13.33. 4. **ST05** (0 of 90 runs; search range 4 pads / 4 chargers / 2.9 MW cannot reach the 12 / 10 / 3.33 MW needed) then **ST09** (3 verified public facts; what is not stated). 5. **Florida Poly missions > FP01**: shuttle $8 out-of-pocket, generalized $24.67, within $30; cab $62.50 not within budget; **FP02**: shuttle $24.67 vs air $46.67. 6. Open the Ask panel (NOVA) and show "How AeroCivic reached this answer" and the offline label.

## EXTENDED TECHNICAL (8-10 min)
Standard, plus: edit ST01 pads to 12 and chargers to 10 (binding moves to Grid power 3.6/h; still 0 of 90 runs because demand is 13.33/h); **Reset to default** returns the verified fixture. FP01: set budget to 10: shuttle remains eligible although its generalized cost ($24.67) exceeds $10 (eligibility uses out-of-pocket fare); set 7: shuttle ineligible. **FP06**: air fare must fall to about $8 for equality; set shuttle minutes to 70: about $14.67. Show proposed questions (e.g. ST07, FP03) as honest "not implemented". Mention cloud safeguards: no model in this panel, per-minute simulation limit, input validation (kWh -5 is rejected with a message), cost-controlled Ask. Run `python3 experimental/tests/test_judge_demo.py` to show reproducibility.
