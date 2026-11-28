# 05 – Does a calculation tool make an LLM reliable for overcurrent relay checks?

**Question:** can an LLM check an overcurrent relay setting on a 20 kV feeder, and does giving it a short-circuit calculation tool (pandapower) make it more accurate than the LLM alone?

## Task (30 cases, `data/cases.json`)
CIGRE MV benchmark grid. For each case the LLM gets the grid data as text and must return: pickup current (= max(1.3 × max load current, 0.1 kA), computed from the given load current), the minimum fault current at the far end of the protected zone, the sensitivity (fault current / pickup) and a verdict (PASS if ≥ 1.5).
Cases vary: upstream grid strength (500–5000 MVA), feeder load (×0.5–1.2), relay and zone (3 options), fault type (3-phase / 2-phase).

## Setups
- **A – LLM alone:** must calculate the fault current by hand from the data in the prompt.
- **B – LLM + tool:** may call `fault_current(bus, case, fault)` (pandapower, IEC 60909).
- **C – reference:** plain script / pandapower (ground truth).

## Scoring
Fault current and sensitivity within ±10 %, pickup within ±1 %, verdict exact. Raw prompts, responses, model name and date are saved in `results/`.

## Checks done before the LLM runs
- Ground truth from pandapower for all 30 cases (`src/make_cases.py`).
- A hand calculation that follows only the prompt data (`src/handcalc.py`) matches pandapower to 0.0 %, so the task is solvable from the prompt alone.
- Scoring harness validated (`src/selftest.py`): an oracle agent scores 30/30, a 5 % error is accepted, a 20 % error scores 0/30.


## Results (snapshot, run on 2026-11-28, Gemini API free tier, temperature 0, 30 cases each)

| Run | Model | Setup | Fault current ±10 % | Sensitivity ±10 % | Verdict | All correct |
|---|---|---|---|---|---|---|
| Quick answer (JSON only, no working, thinking off) | `gemini-flash-lite-latest` (Google alias) | A: alone | 1 / 30 | 1 / 30 | 30 / 30 | 1 / 30 |
| Quick answer | same | B: + tool (33 tool calls) | 30 / 30 | 30 / 30 | 30 / 30 | 30 / 30 |
| Reasoning model, first 6 cases only (stopped early) | `gemini-3-flash-preview` | A: alone | 6 / 6 | 6 / 6 | 6 / 6 | 6 / 6 |
| same | same | B: + tool | 6 / 6 | 6 / 6 | 6 / 6 | 6 / 6 |

![accuracy](results/accuracy_quick.png)

Raw prompts and responses: `results/raw_*.jsonl`.

**Reading:** a small model answering directly cannot get the short-circuit current right (about 0.5 s per case, wrong numbers), but with the pandapower tool it is exact on all 30 cases (about 9 s per case). A strong reasoning model that is allowed to calculate step by step (about 3 min per case) solves the task alone, so on this simple task the tool gives speed (5 s vs 183 s) but no extra correctness.

**Why the verdict is 30/30 even for setup A:** all 30 cases are PASS, so always answering PASS is correct. The verdict is not a useful measure here.

**Limits of this result:** one model per run, one day, free tier, alias model name that Google can change, 30 cases, one grid. The reasoning-model run covers only 6 cases. Re-run with a fixed model name before quoting numbers elsewhere.

## Known weakness
All 30 cases are PASS (sensitivity 3.9–16.5), so the verdict cannot separate good from bad answers. The numeric accuracy of fault current and sensitivity is the main result.

## Limits
Benchmark grid, steady-state, overcurrent only, 3-phase and 2-phase faults, DER out of service. Not for real protection settings.
