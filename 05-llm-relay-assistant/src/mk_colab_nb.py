import nbformat as nbf
R = lambda f: open(f"src/{f}").read()
M, C = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
M("# LLM relay assistant: does a calculation tool help? (Colab runner)\n\nRuns 30 overcurrent-relay cases through **A: Gemini alone** and **B: Gemini + pandapower tool**, then scores them against pandapower ground truth.\n\nBefore running: Colab left sidebar → 🔑 **Secrets** → add `GEMINI_API_KEY` (your AI Studio key) and switch *Notebook access* on. Never paste the key into a cell."),
C("!pip install -q pandapower google-genai\n!mkdir -p /content/src /content/data /content/results"),
C("%%writefile /content/src/grid.py\n" + R("grid.py")),
C("%%writefile /content/src/score.py\n" + R("score.py")),
C("%%writefile /content/src/make_cases.py\n" + R("make_cases.py")),
C("%%writefile /content/src/runner.py\n" + R("runner.py")),
M("## 1. Build the 30 cases with ground truth (pandapower)"),
C("!python /content/src/make_cases.py"),
M("## 2. Connect to Gemini (free tier)"),
C('''import re, time, json, datetime
from google import genai
from google.genai import types
from google.colab import userdata
client = genai.Client(api_key=userdata.get("GEMINI_API_KEY"))
names = [m.name.replace("models/", "") for m in client.models.list()]
bad = ("image", "tts", "live", "audio", "embedding", "robotics", "computer", "gemma", "imagen", "veo", "native")
cands = [n for n in names if "flash" in n and not any(b in n for b in bad)]
print("flash models available:", cands)
MODEL = None
for n in sorted(cands, key=lambda x: (x != "gemini-2.5-flash", "lite" in x, x)):
    try:
        client.models.generate_content(model=n, contents="Reply with the word OK."); MODEL = n; break
    except Exception as e:
        print("not usable:", n, str(e)[:80])
print("Using model:", MODEL, "| date:", datetime.date.today())'''),
C('''def generate(prompt, tool):
    cfg = types.GenerateContentConfig(temperature=0, tools=[tool] if tool else None)
    for attempt in range(6):
        try:
            r = client.models.generate_content(model=MODEL, contents=prompt, config=cfg)
            return (r.text or ""), 0
        except Exception as e:
            if any(k in str(e) for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                time.sleep(20 * (attempt + 1)); continue
            raise
    raise RuntimeError("rate limit not cleared")'''),
M("## 3. Run all cases (resumable: if it stops, run this cell again)\nSleeps between calls to stay under the free-tier rate limit."),
C('''import sys; sys.path.insert(0, "/content/src")
from runner import run_all
cases = json.load(open("/content/data/cases.json"))
SLEEP = 13   # seconds between requests (free tier is a few requests per minute)
run_all(generate, cases, "/content/results/raw.jsonl", MODEL, sleep_s=SLEEP)
print("done")'''),
M("## 4. Results"),
C('''import pandas as pd, matplotlib.pyplot as plt
rows = [json.loads(l) for l in open("/content/results/raw.jsonl")]
df = pd.DataFrame([{**r["score"], "setup": r["setup"], "calls": len(r["tool_calls"]), "error": bool(r["error"])} for r in rows])
summ = df.groupby("setup").agg(cases=("id", "count"), parsed=("parsed", "sum"), fault_current_ok=("ik_ok", "sum"), sensitivity_ok=("sens_ok", "sum"),
                               verdict_ok=("verdict_ok", "sum"), all_ok=("all_ok", "sum"), median_ik_error=("ik_err", "median"), tool_calls=("calls", "sum"), api_errors=("error", "sum"))
summ.index = summ.index.map({"A": "A: LLM alone", "B": "B: LLM + tool"}); print(MODEL, datetime.date.today()); display(summ.round(3))
summ.to_csv("/content/results/summary.csv")
ax = summ[["fault_current_ok", "sensitivity_ok", "all_ok"]].T.plot.bar(figsize=(7, 4), rot=0); ax.set_ylabel("correct cases (of 30)"); ax.set_title(f"{MODEL}: LLM alone vs LLM + tool")
plt.tight_layout(); plt.savefig("/content/results/accuracy.png", dpi=150); plt.show()'''),
C('''!cd /content && zip -qr results.zip results data && echo zipped
from google.colab import files; files.download("/content/results.zip")'''),
]
nb = nbf.v4.new_notebook(); nb.cells = cells
nb.metadata["colab"] = {"provenance": []}
nbf.write(nb, "Colab_LLM_Relay_Assistant.ipynb"); print("cells:", len(cells))
