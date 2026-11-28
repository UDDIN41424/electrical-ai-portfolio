"""Clean APG actual load -> hourly CSV (UTC) with documented fault windows masked."""
import sys; sys.path.insert(0, __file__.rsplit('/',1)[0])
import pandas as pd
from load_apg import load_apg

# Metering faults found in QA (load drops to 100-2800 MW; Austrian load never goes below ~3000 MW)
FAULT_WINDOWS = [("2014-09-26 22:00", "2014-09-27 23:00"), ("2014-12-17 23:00", "2014-12-18 07:00"),
                 ("2015-11-28 23:00", "2015-11-29 22:00"), ("2015-12-24 23:00", "2015-12-25 22:00"),
                 ("2015-12-28 23:00", "2015-12-29 14:00")]

def prepare(csv_dir, start="2012-01-01"):
    s = load_apg(csv_dir)[start:]
    h = s.resample("1h").mean()                      # mean of four 15-min values
    for a, b in FAULT_WINDOWS:
        h[a:b] = float("nan")
    return h

if __name__ == "__main__":
    h = prepare(sys.argv[1])
    h.to_csv(sys.argv[2], header=True)
    low = h[h < 3500]
    print("hours:", len(h), "masked(NaN):", int(h.isna().sum()), "| remaining hours < 3500 MW:", len(low))
    print(low.groupby(low.index.date).size().head(10))
