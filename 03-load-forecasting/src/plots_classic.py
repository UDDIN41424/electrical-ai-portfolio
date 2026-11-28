import pandas as pd, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pathlib import Path
R = Path(__file__).resolve().parents[1]/"results"
P = pd.read_csv(R/"predictions_classic.csv", index_col=0, parse_dates=True)
P.index = pd.DatetimeIndex(P.index.astype(str).str[:19])   # local wall-clock time
lab = {"naive_w1":"Naive: same hour last week","naive_w4":"Naive: mean of last 4 weeks","lgbm":"LightGBM"}
fig, ax = plt.subplots(1,2, figsize=(12,4.2))
w = P["2021-03-01":"2021-03-07 23:00"]
ax[0].plot(w.index, w.y, "k", lw=2, label="Actual")
for m in ("naive_w1","lgbm"): ax[0].plot(w.index, w[m], lw=1.3, label=lab[m])
ax[0].set_title("Example week, March 2021 (day-ahead forecasts)"); ax[0].set_ylabel("Load (MW)"); ax[0].legend(); ax[0].tick_params(axis="x", rotation=30); ax[0].grid(alpha=.3)
for m in ("naive_w1","naive_w4","lgbm"):
    e = (P[m]-P.y).abs().groupby(P.index.hour).mean(); ax[1].plot(e.index, e.values, "o-", ms=3, label=lab[m])
ax[1].set_title("Mean absolute error by hour of day, 2020–2022"); ax[1].set_xlabel("Hour of day (local)"); ax[1].set_ylabel("MAE (MW)"); ax[1].grid(alpha=.3); ax[1].legend()
fig.tight_layout(); fig.savefig(R/"classic_overview.png", dpi=150)
# error by day type
P["type"] = np.where(P.index.dayofweek>=5, "weekend", "weekday")
t = P.groupby("type").apply(lambda g: pd.Series({m:(g[m]-g.y).abs().mean() for m in lab})).round(1); print(t)
q = P.groupby(P.index.month).apply(lambda g: (g.lgbm-g.y).abs().mean()).round(0); print(q.to_string())
