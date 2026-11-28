"""Day-ahead load forecasting, Austria (APG actual load, hourly).

Setting (matches real day-ahead practice): forecast is issued on day D-1 at 10:00 local time
for all 24 hours of day D. Only data up to D-1 09:59 may be used (no leakage).
Models here: naive baselines + LightGBM. Test years 2020, 2021, 2022 with yearly re-training.
"""
import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, holidays, lightgbm as lgb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUT_H = 10   # information cutoff, local hour on D-1

def load_series():
    h = pd.read_csv(ROOT/"data/apg_hourly_2012_2022.csv", index_col=0, parse_dates=True).iloc[:, 0]
    h.index = pd.DatetimeIndex(h.index).tz_convert("Europe/Vienna")
    return h

def make_table(L):
    """One row per target hour; every feature only uses data before the cutoff."""
    days = pd.date_range(L.index.min().normalize().tz_localize(None) + pd.Timedelta(days=30),
                         L.index.max().normalize().tz_localize(None), freq="D")
    at = holidays.country_holidays("AT", years=range(2011, 2024))
    rows = []
    lag = {k: L.shift(k) for k in (48, 168, 336, 504, 672)}
    for D in days:
        idx = pd.date_range(D, periods=24, freq="h", tz="Europe/Vienna")
        idx = idx[idx.normalize().tz_localize(None) == D]            # drop DST artefacts
        prev = D - pd.Timedelta(days=1)
        morn = L[f"{prev:%Y-%m-%d} 00:00":f"{prev:%Y-%m-%d} {CUT_H-1:02d}:00"]
        morn_wk = L[f"{prev-pd.Timedelta(days=7):%Y-%m-%d} 00:00":f"{prev-pd.Timedelta(days=7):%Y-%m-%d} {CUT_H-1:02d}:00"]
        m, mw = morn.mean(), morn_wk.mean()
        last = morn.iloc[-1] if len(morn) else np.nan
        hol = lambda d: d in at
        for t in idx:
            r = dict(t=t, y=L.get(t, np.nan), hour=t.hour, dow=t.dayofweek, month=t.month,
                     doy_s=np.sin(2*np.pi*t.dayofyear/365.25), doy_c=np.cos(2*np.pi*t.dayofyear/365.25),
                     hol=int(hol(D.date())), hol_prev=int(hol((D-pd.Timedelta(days=1)).date())),
                     hol_next=int(hol((D+pd.Timedelta(days=1)).date())),
                     lag48=lag[48].get(t, np.nan), lag168=lag[168].get(t, np.nan), lag336=lag[336].get(t, np.nan),
                     mean4w=np.nanmean([lag[k].get(t, np.nan) for k in (168, 336, 504, 672)]),
                     morn_level=m, morn_ratio=m/mw if mw and mw == mw else np.nan, last_known=last,
                     horizon=int((t - (D - pd.Timedelta(days=1)).tz_localize("Europe/Vienna") - pd.Timedelta(hours=CUT_H)) / pd.Timedelta(hours=1)))
            rows.append(r)
    X = pd.DataFrame(rows).set_index("t")
    return X

FEATS = ["hour","dow","month","doy_s","doy_c","hol","hol_prev","hol_next","lag48","lag168","lag336","mean4w",
         "morn_level","morn_ratio","last_known","horizon"]

def metrics(y, p):
    e = p - y
    return dict(MAE=np.mean(np.abs(e)), RMSE=np.sqrt(np.mean(e**2)), MAPE=100*np.mean(np.abs(e)/y))

if __name__ == "__main__":
    L = load_series()
    X = make_table(L)
    X = X.dropna(subset=["y"])
    X["naive_w1"] = X["lag168"]; X["naive_w4"] = X["mean4w"]
    yr = X.index.year
    params = dict(objective="regression_l1", learning_rate=0.05, num_leaves=63, min_data_in_leaf=50,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, verbose=-1, seed=42, n_jobs=-1)
    # 1) choose number of trees on validation year 2019 (train 2012-2018)
    tr, va = X[yr <= 2018], X[yr == 2019]
    m = lgb.train(params, lgb.Dataset(tr[FEATS], tr.y), 2000, valid_sets=[lgb.Dataset(va[FEATS], va.y)],
                  callbacks=[lgb.early_stopping(100, verbose=False)])
    best = m.best_iteration; print("best_iter on 2019:", best, " val MAE:", round(np.mean(np.abs(m.predict(va[FEATS]) - va.y)), 1))
    # 2) yearly re-training for each test year
    X["lgbm"] = np.nan
    for Y in (2020, 2021, 2022):
        tr = X[yr < Y]; te = X[yr == Y]
        mm = lgb.train(params, lgb.Dataset(tr[FEATS], tr.y), best)
        X.loc[te.index, "lgbm"] = mm.predict(te[FEATS])
    test = X[yr >= 2020].dropna(subset=["naive_w1", "naive_w4", "lgbm"])
    res = []
    for Y, g in test.groupby(test.index.year):
        for mdl in ("naive_w1", "naive_w4", "lgbm"):
            res.append(dict(year=Y, model=mdl, **metrics(g.y, g[mdl]), n=len(g)))
    for mdl in ("naive_w1", "naive_w4", "lgbm"):
        res.append(dict(year="all", model=mdl, **metrics(test.y, test[mdl]), n=len(test)))
    R = pd.DataFrame(res).round(2); R.to_csv(ROOT/"results/metrics_classic.csv", index=False)
    print(R.to_string(index=False))
    test[["y","naive_w1","naive_w4","lgbm"]].to_csv(ROOT/"results/predictions_classic.csv")
    imp = pd.Series(mm.feature_importance("gain"), index=FEATS).sort_values(ascending=False); print((imp/imp.sum()).round(3).head(8))
