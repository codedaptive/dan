"""Token-type breakdown, team-moot, BEFORE 03:34-16:07 vs AFTER (CTX1) 16:12-now.
Per kind/seat/model: tokens per call and $ per hour for each type: uncached input, cache write 5m, cache write 1h,
cache read, output. $ uses agg.price (incl. the Haiku >100k and Sol >272k steps).
Run: python3 -I ctxtypes.py -> ctxtypes.out"""
import pickle, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
TEAM = os.environ.get("TEAM", "moot"); SUF = "" if TEAM == "moot" else f"-{TEAM}"
def _w(name, dflt):
    a, b = os.environ.get(name, dflt).split(",")
    return agg.T(a), (agg.T(b) if b else agg.NOW)
# defaults: moot either side of the CTX1 restart. forge: W_BEFORE=2026-10-24T00:18,2026-10-25T22:44 W_AFTER=2026-10-25T22:44,
W = [("BEFORE", *_w("W_BEFORE", "2026-10-25T03:34,2026-10-25T16:07")), ("AFTER", *_w("W_AFTER", "2026-10-25T16:12,"))]
H = {n: (b - a) / 3600 for n, a, b in W}
TY = ["inp", "w5", "w1", "rd", "out"]
S = collections.defaultdict(lambda: dict(calls=0, tok=[0] * 5, usd=[0.0] * 5))
for r in recs:
    a = agg.attribute(r["file"])
    if a["team"] != TEAM: continue
    kind = a["kind"]
    seat = (seat_of(a["agent"]) or a["role"]) if kind == "sub" else a["role"]
    for c in r["calls"]:
        if not c["fam"] or not c["t"]: continue
        w = next((n for n, x, y in W if x <= c["t"] < y), None)
        if not w: continue
        pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; p = agg.price(c["fam"], pr)
        for key in [(w, kind, seat, c["fam"]), (w, kind, "ALL", ""), (w, "all", "ALL", "")]:
            s = S[key]; s["calls"] += 1
            for i, t in enumerate(TY):
                s["tok"][i] += c[t]; s["usd"][i] += c[t] * p[i] / 1e6
def line(w, k, s):
    n = s["calls"]; tot = sum(s["usd"])
    toks = " ".join(f"{s['tok'][i]/n/1e3:6.1f}k" for i in range(5))
    usd = " ".join(f"${s['usd'][i]/max(H[w], 1e-9):6.2f}" for i in range(5))
    shr = " ".join(f"{s['usd'][i]/max(tot, 1e-9):4.0%}" for i in range(5))
    return f"{w:6s} {k[0]:4s} {k[1][:24]:24s} {k[2]:6s} calls/h {n/max(H[w], 1e-9):6.0f} | per call: {toks} | $/h: {usd} = ${tot/max(H[w], 1e-9):6.2f} | share {shr}"
o = [f"team-{TEAM} BEFORE ({H['BEFORE']:.1f} h) vs AFTER ({H['AFTER']:.1f} h) [windows: W_BEFORE/W_AFTER env]",
     "types in order: uncached input | cache write 5m | cache write 1h | cache read | output"]
order = sorted({k[1:] for k in S}, key=lambda k: (k[1] != "ALL" or k[0] != "all", k[1] != "ALL", -sum(S[("AFTER",) + k]["usd"]) - sum(S[("BEFORE",) + k]["usd"])))
for k in order:
    for w in ("BEFORE", "AFTER"):
        s = S.get((w,) + k)
        if s and s["calls"] and sum(S[("AFTER",) + k]["usd"]) + sum(S[("BEFORE",) + k]["usd"]) > 3: o.append(line(w, k, s))
open(os.path.join(HERE, f"ctxtypes{SUF}.out"), "w").write("\n".join(o))
