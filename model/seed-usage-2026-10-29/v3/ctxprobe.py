"""Do mid-run compactions hurt? Subagent runs in team-moot since 10-24 00:18: compacted vs not, per seat and model.
Also standing sessions: compactions by trigger (auto / idle / manual) and pre-token size. Writes ctxprobe.out."""
import pickle, os, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of, outcome, handbacks, wilson
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
hb = handbacks(); T0 = agg.T("2026-10-24T00:18")
STOP = {"request-lead": ("blocked", "rescope"), "preflight-checker": ("RED",), "change-reviewer": ("FAIL", "RED", "RESCOPE"),
        "port-coder": ("blocked",), "mechanical-coder": ("blocked",), "test-writer": ("blocked",)}
G = collections.defaultdict(lambda: {"c": [], "n": []}); trig = collections.Counter(); pre = collections.defaultdict(list)
for r in recs:
    a = agg.attribute(r["file"])
    if a["team"] != "moot" or not r["calls"] or r["calls"][0]["t"] is None or r["calls"][0]["t"] < T0: continue
    if a["kind"] == "main":
        for t, p, q, tg in r["compactions"]:
            if t and t >= T0: trig[(a["role"], tg)] += 1; pre[(a["role"], tg)].append(p or 0)
        continue
    seat = seat_of(a["agent"])
    if not seat: continue
    cs = [c for c in r["calls"] if c["fam"]]
    if len(cs) < 2: continue
    fam = collections.Counter(c["fam"] for c in cs).most_common(1)[0][0]
    usd = 0.0
    for c in cs:
        pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; p = agg.price(c["fam"], pr)
        usd += (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6
    peak = max(c["inp"] + c["w5"] + c["w1"] + c["rd"] for c in cs)
    x = dict(usd=usd, mins=(cs[-1]["t"] - cs[0]["t"]) / 60, out=outcome(seat, hb.get(r["file"])), hb=r["file"] in hb, peak=peak)
    G[(seat, fam)]["c" if r["compactions"] else "n"].append(x)
o = ["SUBAGENT RUNS since 10-24 00:18 (moot): compacted mid-run vs not. stop = blocked/RED/FAIL per seat; coder 'blocked' parse is rough"]
for (seat, fam), v in sorted(G.items(), key=lambda kv: -len(kv[1]["c"])):
    c, n = v["c"], v["n"]
    if len(c) < 3: continue
    def line(xs):
        rep = [x for x in xs if x["hb"]]; k = sum(x["out"] in STOP.get(seat, ()) for x in rep)
        ci = wilson(k, len(rep)) if rep else ("", "")
        return (f"n={len(xs):4d} stop {k/len(rep):.0%} [{ci[0]:.0%}-{ci[1]:.0%}] " if rep else f"n={len(xs):4d} ") + \
               f"${statistics.median(x['usd'] for x in xs):.2f} {statistics.median(x['mins'] for x in xs):.0f}m peak {statistics.median(x['peak'] for x in xs)/1e3:.0f}k"
    o.append(f"{seat:18s} {fam:6s} | compacted: {line(c)} | not: {line(n)} | share compacted {len(c)/(len(c)+len(n)):.0%}")
o.append("\nSTANDING SESSIONS since 10-24 00:18: compactions by trigger (count, median pre-tokens)")
for (role, tg), k in sorted(trig.items(), key=lambda kv: -kv[1]):
    o.append(f"  {role:32s} {str(tg):8s} {k:4d}  median pre {statistics.median(pre[(role, tg)])/1e3:.0f}k")
open(os.path.join(HERE, "ctxprobe.out"), "w").write("\n".join(o))
