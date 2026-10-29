"""Subagents that sit waiting: within each subagent run (team-moot, since 10-24 00:18), gaps of 5+ minutes between
its own calls. Per seat and model: runs with a long wait, total waiting hours, longest wait, and $ lost to cache misses
on the call after each wait. Writes waitprobe.out."""
import pickle, os, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
T0 = agg.T("2026-10-24T00:18")
G = collections.defaultdict(lambda: dict(runs=0, waited=0, hours=0.0, longest=0.0, lost=0.0, gaps=0, cached_after=[]))
for r in recs:
    if "/subagents/" not in r["file"]: continue
    a = agg.attribute(r["file"])
    if a["team"] != "moot": continue
    seat = seat_of(a["agent"]) or a["role"]
    cs = [c for c in r["calls"] if c["fam"] and c["t"] and c["t"] >= T0]
    if len(cs) < 2: continue
    fam = collections.Counter(c["fam"] for c in cs).most_common(1)[0][0]
    g = G[(seat, fam)]; g["runs"] += 1; w = False
    for p, c in zip(cs, cs[1:]):
        gap = c["t"] - p["t"]
        if gap < 300: continue
        w = True; g["gaps"] += 1; g["hours"] += gap / 3600; g["longest"] = max(g["longest"], gap / 3600)
        pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; q = agg.price(c["fam"], pr)
        g["lost"] += (c["inp"] * (q[0] - q[3]) + c["w5"] * (q[1] - q[3]) + c["w1"] * (q[2] - q[3])) / 1e6
        if pr: g["cached_after"].append(c["rd"] / pr)
    g["waited"] += w
o = ["Subagent waits of 5+ min between a run's own calls (moot, since 10-24 00:18)",
     "seat model: runs | runs that waited | waits | waiting hours | longest wait h | median cached share after a wait | $ lost to the cold call after the wait"]
for k, g in sorted(G.items(), key=lambda kv: -kv[1]["hours"]):
    if not g["gaps"]: continue
    o.append(f"{k[0]:22s} {k[1]:6s} runs {g['runs']:5d} | waited {g['waited']:4d} ({g['waited']/g['runs']:.0%}) | waits {g['gaps']:5d} | {g['hours']:7.1f} h | max {g['longest']:4.1f} h | cached after {statistics.median(g['cached_after']):.0%} | lost ${g['lost']:7.2f}")
open(os.path.join(HERE, "waitprobe.out"), "w").write("\n".join(o))
