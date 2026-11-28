import json, re
TOL = 0.10   # +-10 % on fault current and sensitivity; pickup +-1 %
def parse(text):
    m = re.findall(r"\{[^{}]*\}", text or "", flags=re.S)
    for s in reversed(m):
        try: return json.loads(s)
        except Exception: pass
    return None
def score(case, answer_text):
    a, t = parse(answer_text), case["truth"]
    r = dict(id=case["id"], parsed=a is not None, pickup_ok=False, ik_ok=False, sens_ok=False, verdict_ok=False, ik_err=None)
    if not a: return r
    def rel(x, y): return abs(float(x) - y) / y
    try:
        r["pickup_ok"] = rel(a["pickup_ka"], t["pickup_ka"]) <= 0.01
        r["ik_err"] = rel(a["ik_min_ka"], t["ik_min_ka"]); r["ik_ok"] = r["ik_err"] <= TOL
        r["sens_ok"] = rel(a["sensitivity"], t["sensitivity"]) <= TOL
        r["verdict_ok"] = str(a["verdict"]).upper() == t["verdict"]
    except Exception: pass
    r["all_ok"] = r["pickup_ok"] and r["ik_ok"] and r["sens_ok"] and r["verdict_ok"]
    return r
