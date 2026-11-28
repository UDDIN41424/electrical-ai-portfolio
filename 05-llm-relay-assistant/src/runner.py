"""Runs the 30 cases through setup A (LLM alone) and setup B (LLM + pandapower tool). Resumable."""
import json, os, time, datetime, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grid import task_prompt, call_tool, RELAYS
from score import score

PROMPT_A = "\n\nCalculate the fault current by hand from the data above. You have no tools. Show brief working, then give the final JSON."
PROMPT_B = "\n\nYou have a tool `fault_current(bus, case, fault)` that runs the IEC 60909 short-circuit calculation on this grid. Use it for the fault current instead of calculating by hand, then give the final JSON."

def run_all(generate, cases, out_path, model_name, setups=("A", "B"), sleep_s=0.0):
    """generate(prompt, tool_fn_or_None) -> (answer_text, n_tool_calls). Appends one JSON line per (case, setup)."""
    done = set()
    if os.path.exists(out_path):
        done = {(r["id"], r["setup"]) for r in map(json.loads, open(out_path))}
    for c in cases:
        for s in setups:
            if (c["id"], s) in done: continue
            calls = []
            def tool(bus: int, case: str, fault: str) -> dict:
                """Initial symmetrical short-circuit current Ik'' (kA) at a bus of the grid in this task.
                Args: bus: bus index 0-14. case: 'max' or 'min'. fault: '3ph' or '2ph'."""
                r = call_tool(c, "fault_current", dict(bus=bus, case=case, fault=fault)); calls.append(dict(bus=bus, case=case, fault=fault, result=r)); return r
            prompt = task_prompt(c) + (PROMPT_A if s == "A" else PROMPT_B)
            t0 = time.time()
            try: text, _ = generate(prompt, tool if s == "B" else None); err = None
            except Exception as e: text, err = "", repr(e)[:300]
            rec = dict(id=c["id"], setup=s, model=model_name, date=datetime.date.today().isoformat(), prompt=prompt,
                       response=text, tool_calls=calls, error=err, seconds=round(time.time() - t0, 1), score=score(c, text))
            with open(out_path, "a") as f: f.write(json.dumps(rec) + "\n")
            if sleep_s: time.sleep(sleep_s)
