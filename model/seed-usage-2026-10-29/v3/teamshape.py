"""Shape of a team's work since 10-24 00:18: standing sessions and subagent types, with runs, calls and $.
Also, for standing sessions: wakes (first call of a new user turn), calls per wake, $ per wake, and cold wakes
(gap >= 5 min since the session's previous call) with their $ lost to cache rewrite. Baseline for v1 -> v2.
Run: TEAM=forge python3 -I teamshape.py -> teamshape-<team>.out"""
import pickle, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
TEAM = os.environ.get("TEAM", "forge")
A, B = (os.environ.get("WIN", "2026-10-24T00:18,").split(","))
T0 = agg.T(A); T1 = agg.T(B) if B else agg.NOW
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
def cost(c):
    p = agg.price(c["fam"], c["inp"] + c["w5"] + c["w1"] + c["rd"])
    return (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6
SUB = collections.defaultdict(lambda: [0, 0, 0.0])
MAIN = collections.defaultdict(lambda: dict(calls=0, usd=0.0, wakes=0, wake_calls=0, wake_usd=0.0, cold=0, cold_lost=0.0, fam=collections.Counter()))
for r in recs:
    a = agg.attribute(r["file"])
    if a["team"] != TEAM: continue
    cs = [c for c in r["calls"] if c["fam"] and c["t"] and T0 <= c["t"] < T1]
    if not cs: continue
    if a["kind"] == "sub":
        x = SUB[a["agent"]]; x[0] += 1; x[1] += len(cs); x[2] += sum(cost(c) for c in cs); continue
    m = MAIN[a["name"]]; prev_t = None; prev_turn = None
    for c in cs:
        u = cost(c); m["calls"] += 1; m["usd"] += u; m["fam"][c["fam"]] += 1
        if c.get("turn") != prev_turn:
            m["wakes"] += 1
            if prev_t and c["t"] - prev_t >= 300:
                p = agg.price(c["fam"], c["inp"] + c["w5"] + c["w1"] + c["rd"])
                m["cold"] += 1; m["cold_lost"] += (c["inp"] * (p[0] - p[3]) + c["w5"] * (p[1] - p[3]) + c["w1"] * (p[2] - p[3])) / 1e6
        m["wake_calls"] += 1; m["wake_usd"] += u
        prev_t = c["t"]; prev_turn = c.get("turn")
h = (T1 - T0) / 3600
o = [f"team-{TEAM}, {A} to {B or 'now'} ({h:.1f} h)", "", "Standing sessions: calls | $ | wakes (new user turns) | calls/wake | $/wake | cold wakes (gap>=5m) | $ lost on cold wakes | model"]
tot = 0
for n, m in sorted(MAIN.items(), key=lambda kv: -kv[1]["usd"]):
    tot += m["usd"]; w = max(1, m["wakes"])
    o.append(f"{n[:26]:26s} calls {m['calls']:5d} | ${m['usd']:7.2f} | wakes {m['wakes']:4d} | {m['calls']/w:5.1f} | ${m['usd']/w:5.2f} | cold {m['cold']:4d} | ${m['cold_lost']:6.2f} | {m['fam'].most_common(1)[0][0]}")
o.append(f"standing total ${tot:.2f} (${tot/h:.2f}/h)")
o.append("\nSubagent types: runs | calls | $")
st = 0
for n, x in sorted(SUB.items(), key=lambda kv: -kv[1][2]):
    st += x[2]; o.append(f"{n[:40]:40s} runs {x[0]:4d} | calls {x[1]:6d} | ${x[2]:7.2f}")
o.append(f"subagent total ${st:.2f} (${st/h:.2f}/h)")
open(os.path.join(HERE, f"teamshape-{TEAM}.out"), "w").write("\n".join(o))
