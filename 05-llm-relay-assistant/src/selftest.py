"""Harness check without any LLM: oracle answers must score 100 %, perturbed/naive answers must not."""
import json, sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from grid import task_prompt, call_tool, RELAYS, SENS_REQ
from score import score
cases = json.load(open(__file__.rsplit("/", 2)[0] + "/data/cases.json"))
def answer(c, k_ik=1.0):  # a perfect tool-using agent (k_ik scales the fault current to simulate errors)
    far = RELAYS[c["relay"]][2]; ik = call_tool(c, "fault_current", dict(bus=far, case="min", fault=c["fault"]))["ikss_ka"] * k_ik
    pick = max(1.3 * c["truth"]["i_load_ka"], 0.1); s = ik / pick
    return json.dumps(dict(pickup_ka=pick, ik_min_ka=ik, sensitivity=s, verdict="PASS" if s >= SENS_REQ else "FAIL"))
for name, k in (("oracle (tool-calling agent)", 1.0), ("5 % error", 1.05), ("20 % error", 1.2)):
    res = [score(c, answer(c, k)) for c in cases]
    print(f"{name:30s} all correct: {sum(r['all_ok'] for r in res)}/30")
print("\n--- example prompt (case C01) ---\n" + task_prompt(cases[0]))
