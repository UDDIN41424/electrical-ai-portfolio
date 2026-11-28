import itertools, json, random, sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from grid import RELAYS, truth
grid = list(itertools.product([500, 1000, 2500, 5000], [0.5, 0.8, 1.0, 1.2], list(RELAYS), ["3ph", "2ph"]))
random.Random(42).shuffle(grid)
cases = []
for i, (s, l, r, f) in enumerate(grid[:30]):
    p = dict(id=f"C{i+1:02d}", s_sc_mva=s, load_scale=l, relay=r, fault=f)
    p["truth"] = truth(p); cases.append(p)
json.dump(cases, open(__file__.rsplit("/", 2)[0] + "/data/cases.json", "w"), indent=1)
import pandas as pd
d = pd.DataFrame([{**{k: c[k] for k in ("id", "s_sc_mva", "load_scale", "relay", "fault")}, **c["truth"]} for c in cases]).round(3)
print(d.to_string(index=False)); print(d.verdict.value_counts().to_dict())
