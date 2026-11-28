"""Load the APG 'Actual total load' archive (Gesamtlast.zip) into one clean UTC series.

APG files are in local time (CET/CEST). The repeated hour at the end of daylight saving
is written as '2A' (first, CEST) and '2B' (second, CET). We convert everything to UTC.
"""
import glob, sys
import pandas as pd

def load_apg(csv_dir):
    parts = []
    for f in sorted(glob.glob(f"{csv_dir}/*English.csv")):
        d = pd.read_csv(f, encoding="utf-8-sig", usecols=[0, 2], names=["t", "mw"], header=0)
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    is_a = d.t.str.contains(r" 2A:", regex=True)
    is_b = d.t.str.contains(r" 2B:", regex=True)
    d["t"] = pd.to_datetime(d.t.str.replace(" 2A:", " 02:").str.replace(" 2B:", " 02:"))
    local = d.t.dt.tz_localize("Europe/Vienna", ambiguous=(~is_b).to_numpy(), nonexistent="shift_forward")
    d["mw"] = pd.to_numeric(d.mw, errors="coerce")
    s = pd.Series(d.mw.to_numpy(), index=local.dt.tz_convert("UTC"), name="load_mw")
    return s.sort_index()

if __name__ == "__main__":
    s = load_apg(sys.argv[1])
    print(s.index.min(), s.index.max(), len(s), "dup:", s.index.duplicated().sum(), "nan:", s.isna().sum())
    full = pd.date_range(s.index.min(), s.index.max(), freq="15min")
    print("missing 15-min steps:", len(full.difference(s.index)))
