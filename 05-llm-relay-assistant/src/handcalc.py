"""Hand-calculation reference (what a careful engineer/LLM would do from the prompt data alone)."""
import json, math, sys; sys.path.insert(0, __file__.rsplit("/", 1)[0])
from grid import build, PATHS, RELAYS
def ik_hand(p, kt=False):
    net = build(p); t_idx, lines = PATHS[p["relay"]]; t = net.trafo.loc[t_idx]
    c, Un, Uhv = 1.0, 20.0, 110.0
    smin = net.ext_grid.s_sc_min_mva.iloc[0]; rx = net.ext_grid.rx_min.iloc[0]
    zq = c * Uhv**2 / smin * (Un / Uhv) ** 2
    xq = zq / math.sqrt(1 + rx**2); rq = rx * xq
    zt = t.vk_percent / 100 * Un**2 / t.sn_mva; rt = t.vkr_percent / 100 * Un**2 / t.sn_mva; xt = math.sqrt(zt**2 - rt**2)
    if kt: k = 0.95 * 1.0 / (1 + 0.6 * (xt / (Un**2 / t.sn_mva))); rt, xt = rt * k, xt * k
    R = rq + rt; X = xq + xt
    for li in lines:
        l = net.line.loc[li]; R += 1.24 * l.r_ohm_per_km * l.length_km; X += l.x_ohm_per_km * l.length_km
    i3 = c * Un / (math.sqrt(3) * math.hypot(R, X))
    return i3 * (math.sqrt(3) / 2 if p["fault"] == "2ph" else 1)
if __name__ == "__main__":
    cases = json.load(open(__file__.rsplit("/", 2)[0] + "/data/cases.json")); errs = []
    for c in cases:
        h = ik_hand(c); errs.append((h - c["truth"]["ik_min_ka"]) / c["truth"]["ik_min_ka"])
    print("hand calc vs pandapower Ik_min, relative error: min %.1f%%  max %.1f%%  mean %.1f%%" % (100*min(errs), 100*max(errs), 100*sum(errs)/len(errs)))
    for kt in (True,):
        e2 = [(ik_hand(c, kt) - c["truth"]["ik_min_ka"]) / c["truth"]["ik_min_ka"] for c in cases]; print("with transformer correction factor K_T: min %.1f%% max %.1f%%" % (100*min(e2), 100*max(e2)))
