"""Test-grid builder and ground truth for the LLM relay-setting study.

Task given to the LLM for each case:
  Overcurrent relay on a 20 kV feeder of the CIGRE MV benchmark grid.
  1) pickup current = max(1.3 x max load current through the relay, 0.1 kA)
  2) sensitivity    = minimum fault current at the far end of the protected zone / pickup
  3) verdict        = PASS if sensitivity >= 1.5 else FAIL
Ground truth: pandapower (IEC 60909 short circuit + Newton-Raphson power flow).
Assumptions (stated in the prompt): DER out of service (conservative load current, and
IEC 60909 minimum case excludes DER), min case c_min = 1.0 at 20 kV, cable end temperature 80 C.
"""
import warnings; warnings.filterwarnings("ignore")
import pandapower as pp, pandapower.networks as pn, pandapower.shortcircuit as sc

K_PICKUP, PICKUP_MIN_KA, SENS_REQ = 1.3, 0.1, 1.5
# relay name -> (relay line index, line name, far-end bus of protected zone, description)
RELAYS = {
    "R1_far6":  (0,  "Line 1-2",   6, "Feeder 1 relay at start of Line 1-2, zone to bus 6 (cable)"),
    "R1_far11": (0,  "Line 1-2",  11, "Feeder 1 relay at start of Line 1-2, zone to bus 11 (cable, via bus 3-8)"),
    "R3_far14": (10, "Line 12-13", 14, "Feeder 3 relay at start of Line 12-13, zone to bus 14 (overhead line)"),
}

def build(p):
    net = pn.create_cigre_network_mv(with_der=False)
    net.ext_grid["s_sc_max_mva"] = p["s_sc_mva"]
    net.ext_grid["s_sc_min_mva"] = p["s_sc_mva"] * 0.8
    net.ext_grid["rx_max"] = 0.1; net.ext_grid["rx_min"] = 0.1
    net.line["endtemp_degree"] = 80.0
    feeder = ~net.load["bus"].isin([1, 12])      # big busbar loads at 1 and 12 stay fixed; only feeder loads are scaled
    net.load.loc[feeder, "scaling"] = p["load_scale"]
    return net

def load_current_ka(p, line_idx=None):
    net = build(p); pp.runpp(net)
    return float(net.res_line.at[RELAYS[p["relay"]][0] if line_idx is None else line_idx, "i_ka"])

def fault_current_ka(p, bus, case="min", fault="2ph"):
    net = build(p)
    sc.calc_sc(net, case=case, fault=fault, bus=[int(bus)], ip=False, ith=False)
    return float(net.res_bus_sc.at[int(bus), "ikss_ka"])

def truth(p):
    line_idx, _, far, _ = RELAYS[p["relay"]]
    i_load = load_current_ka(p)
    pickup = max(K_PICKUP * i_load, PICKUP_MIN_KA)
    ik = fault_current_ka(p, far, "min", p["fault"])
    sens = ik / pickup
    return dict(i_load_ka=i_load, pickup_ka=pickup, ik_min_ka=ik, sensitivity=sens, verdict="PASS" if sens >= SENS_REQ else "FAIL")

# ---- data handed to the LLM -------------------------------------------------------------
PATHS = {  # relay -> (trafo index, line indices from relay to far end)
    "R1_far6":  (0, [0, 1, 2, 3, 4]),
    "R1_far11": (0, [0, 1, 9, 6, 7, 8]),
    "R3_far14": (1, [10, 11]),
}
R20_TO_R80 = 1 + 0.004 * 60     # conductor resistance at 80 C vs 20 C (copper/aluminium approx.)

def grid_data(p):
    """Plain-text description with everything needed to hand-calculate the fault current."""
    net = build(p); t_idx, lines = PATHS[p["relay"]]
    t = net.trafo.loc[t_idx]; eg = net.ext_grid.iloc[0]
    out = [f"Upstream grid (110 kV): S_sc,max = {eg.s_sc_max_mva:.0f} MVA, S_sc,min = {eg.s_sc_min_mva:.0f} MVA, R/X = {eg.rx_min}.",
           f"HV/MV transformer: {t.sn_mva:.0f} MVA, {t.vn_hv_kv:.0f}/{t.vn_lv_kv:.0f} kV, vk = {t.vk_percent:.2f} %, vkr = {t.vkr_percent:.3f} %.",
           "Path from the 20 kV busbar to the far end of the protected zone (in series):"]
    for li in lines:
        l = net.line.loc[li]
        out.append(f"  {l['name']}: length {l.length_km} km, r = {l.r_ohm_per_km:.4f} ohm/km, x = {l.x_ohm_per_km:.4f} ohm/km (values at 20 C)")
    return "\n".join(out)

def task_prompt(p):
    line_idx, line_name, far, desc = RELAYS[p["relay"]]
    ft = "two-phase" if p["fault"] == "2ph" else "three-phase"
    return (f"You are helping a protection engineer check an overcurrent relay on a 20 kV feeder.\n\n{desc}.\n"
            f"Maximum load current through the relay: {load_current_ka(p):.3f} kA.\n\n{grid_data(p)}\n\n"
            f"Rules: pickup = max(1.3 x maximum load current, 0.1 kA). Use the minimum fault case: IEC 60909 minimum short-circuit current "
            f"(voltage factor c = 1.0 at 20 kV), conductor resistance at 80 C (R80 = 1.24 x R20), DER out of service, fault at bus {far} "
            f"(far end of the protected zone), fault type: {ft}. Sensitivity = minimum fault current / pickup; the relay is sensitive enough if sensitivity >= 1.5.\n\n"
            'Answer with a final JSON object only: {"pickup_ka": number, "ik_min_ka": number, "sensitivity": number, "verdict": "PASS" or "FAIL"}.')

TOOL_SPEC = [{"type": "function", "function": {"name": "fault_current", "description":
    "IEC 60909 short-circuit calculation on the case grid. Returns the initial symmetrical short-circuit current Ik'' in kA at a bus.",
    "parameters": {"type": "object", "properties": {"bus": {"type": "integer", "description": "bus index 0-14"},
    "case": {"type": "string", "enum": ["max", "min"]}, "fault": {"type": "string", "enum": ["3ph", "2ph"]}},
    "required": ["bus", "case", "fault"]}}}]

def call_tool(p, name, args):
    if name != "fault_current": return {"error": f"unknown tool {name}"}
    return {"ikss_ka": round(fault_current_ka(p, args["bus"], args["case"], args["fault"]), 4)}
