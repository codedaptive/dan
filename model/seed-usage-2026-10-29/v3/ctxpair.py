"""Same sweep pair, either side of the CTX1 restart: runs that started 14:39-16:07 (old context settings) vs 16:12-now (CTX1).
Per seat x model x effort: runs, $/run, minutes, peak prompt median/p90, share of $ above the price step.
Run: python3 -I ctxpair.py -> ctxpair.out"""
import pickle, os, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
W = [("OLD", agg.T("2026-10-25T14:39"), agg.T("2026-10-25T16:07")), ("CTX1", agg.T("2026-10-25T16:12"), agg.NOW)]
G = collections.defaultdict(lambda: [0, 0.0, [], [], 0.0])
for r in recs:
    if "/subagents/" not in r["file"]: continue
    a = agg.attribute(r["file"])
    if a["team"] != "moot": continue
    cs = [c for c in r["calls"] if c["fam"] and c["t"]]
    if not cs: continue
    w = next((n for n, x, y in W if x <= cs[0]["t"] < y), None)
    if not w: continue
    seat = seat_of(a["agent"]) or a["role"]
    fam = collections.Counter(c["fam"] for c in cs).most_common(1)[0][0]
    eff = a["agent_eff"] or collections.Counter(c.get("eff") for c in cs).most_common(1)[0][0]
    usd = big = 0.0; peak = 0
    for c in cs:
        pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; p = agg.price(c["fam"], pr)
        u = (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6
        usd += u; peak = max(peak, pr)
        if p is not agg.PRICE.get(c["fam"]): big += u
    g = G[(seat, fam, eff, w)]; g[0] += 1; g[1] += usd; g[2].append(peak); g[3].append((cs[-1]["t"] - cs[0]["t"]) / 60); g[4] += big
def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))]
o = ["Runs by start time: OLD 14:39-16:07 vs CTX1 16:12-now. runs | $/run | median minutes | peak prompt median / p90 (k) | share of $ above price step"]
for k in sorted({k[:3] for k in G}):
    for w in ("OLD", "CTX1"):
        g = G.get(k + (w,))
        if not g: continue
        o.append(f"{k[0][:20]:20s} {k[1]:6s} {str(k[2]):6s} {w:4s} runs {g[0]:4d} | ${g[1]/g[0]:6.3f} | {statistics.median(g[3]):5.1f}m | "
                 f"{statistics.median(g[2])/1e3:5.0f}k / {q(g[2], .9)/1e3:5.0f}k | {g[4]/max(g[1], 1e-9):5.1%}")
open(os.path.join(HERE, "ctxpair.out"), "w").write("\n".join(o))
