"""CTX1 token check: team-moot before vs after the 16:07-16:12 restart (1M Sol window, default compaction, 1h cache).
BEFORE = 03:34-16:07 (pro-only, v3 roster, compaction capped, 5m cache). AFTER = 16:12-now.
Per window and per seat x model: calls, $, $/hour, prompt median/p90, cached share, share of calls over the big-context
price step and the $ that step added, compactions. Main sessions: cache after 5+ min gaps. Subagent runs: $ per run.
Run: python3 -I ctxcheck.py   -> ctxcheck.out"""
import pickle, os, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
W = [("BEFORE", agg.T("2026-10-25T03:34"), agg.T("2026-10-25T16:07")), ("AFTER", agg.T("2026-10-25T16:12"), agg.NOW)]
def win(t): return next((n for n, a, b in W if t and a <= t < b), None)
HOURS = {n: (b - a) / 3600 for n, a, b in W}

def cost(c, big=True):
    pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]
    p = agg.price(c["fam"], pr) if big else agg.PRICE[c["fam"]]
    return (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6, pr

def bigstep(fam): return {"sol": agg.SOL_BIG, "haiku": agg.HAIKU_BIG}.get(fam)

S = collections.defaultdict(lambda: dict(calls=0, usd=0.0, extra=0.0, prompts=[], cached=0, ptot=0, big=0, out=0))
RUNS = collections.defaultdict(lambda: [0, 0.0, []])            # (win, seat, fam) -> runs, $, peak prompts
COMP = collections.defaultdict(list)                             # (win, kind, trigger) -> preTokens
GAP = collections.defaultdict(lambda: [0, 0, 0, 0.0])           # (win, fam) -> calls, prompt, cached, $ lost
TOT = collections.defaultdict(float)
for r in recs:
    a = agg.attribute(r["file"])
    if a["team"] != "moot": continue
    kind = a["kind"]
    seat = (seat_of(a["agent"]) or a["role"]) if kind == "sub" else a["role"]
    for (t, pre, post, trig) in r["compactions"]:
        w = win(t)
        if w: COMP[(w, kind, trig)].append(pre)
    prev = None; run = collections.defaultdict(lambda: [0.0, 0, collections.Counter()])
    for c in r["calls"]:
        if not c["fam"] or not c["t"]: prev = c["t"]; continue
        w = win(c["t"])
        if w:
            usd, pr = cost(c); base, _ = cost(c, big=False)
            s = S[(w, kind, seat, c["fam"])]
            s["calls"] += 1; s["usd"] += usd; s["extra"] += usd - base; s["prompts"].append(pr)
            s["cached"] += c["rd"]; s["ptot"] += pr; s["out"] += c["out"]
            b = bigstep(c["fam"]); s["big"] += bool(b and pr > b)
            TOT[(w, kind)] += usd
            x = run[w]; x[0] += usd; x[1] = max(x[1], pr); x[2][c["fam"]] += 1
            if kind == "main" and prev and c["t"] - prev >= 300 and pr > 20000:
                p = agg.price(c["fam"], pr); g = GAP[(w, c["fam"])]
                g[0] += 1; g[1] += pr; g[2] += c["rd"]
                g[3] += (c["inp"] * (p[0] - p[3]) + c["w5"] * (p[1] - p[3]) + c["w1"] * (p[2] - p[3])) / 1e6
        prev = c["t"]
    if kind == "sub":
        for w, (usd, peak, fams) in run.items():
            k = RUNS[(w, seat, fams.most_common(1)[0][0])]; k[0] += 1; k[1] += usd; k[2].append(peak)

def q(v, p): v = sorted(v); return v[min(len(v) - 1, int(p * len(v)))] if v else 0
o = [f"team-moot, BEFORE 03:34-16:07 ({HOURS['BEFORE']:.1f} h) vs AFTER 16:12-now ({HOURS['AFTER']:.1f} h). $ = API-equivalent list price."]
for w in ("BEFORE", "AFTER"):
    m, s = TOT[(w, "main")], TOT[(w, "sub")]
    o.append(f"{w:6s}: total ${m + s:8.2f}  (${(m + s) / HOURS[w]:6.2f}/h)  standing sessions ${m:8.2f} (${m / HOURS[w]:5.2f}/h)  subagents ${s:8.2f} (${s / HOURS[w]:5.2f}/h)")
o.append("\nBy kind/seat/model: calls | $ | $/h | prompt median / p90 (k) | cached | calls over price step | $ added by the step")
keys = sorted({k[1:] for k in S}, key=lambda k: -(S[("AFTER",) + k]["usd"] + S[("BEFORE",) + k]["usd"]))
for k in keys:
    for w in ("BEFORE", "AFTER"):
        s = S.get((w,) + k)
        if not s or not s["calls"]: continue
        o.append(f"{w:6s} {k[0]:4s} {k[1][:24]:24s} {k[2]:6s} calls {s['calls']:5d} | ${s['usd']:8.2f} | ${s['usd']/HOURS[w]:6.2f}/h | "
                 f"{statistics.median(s['prompts'])/1e3:5.0f}k / {q(s['prompts'], .9)/1e3:5.0f}k | {s['cached']/max(1, s['ptot']):5.1%} | "
                 f"big {s['big']:4d} | +${s['extra']:6.2f}")
o.append("\nSubagent runs (by window of their calls): runs | $ per run | peak prompt median / p90 / max (k)")
for k in sorted({k[1:] for k in RUNS}):
    for w in ("BEFORE", "AFTER"):
        x = RUNS.get((w,) + k)
        if not x: continue
        o.append(f"{w:6s} {k[0][:22]:22s} {k[1]:6s} runs {x[0]:4d} | ${x[1]/x[0]:6.2f}/run | {statistics.median(x[2])/1e3:5.0f}k / {q(x[2], .9)/1e3:5.0f}k / {max(x[2])/1e3:5.0f}k")
o.append("\nCompactions: count | median tokens before")
for k in sorted(COMP):
    o.append(f"{k[0]:6s} {k[1]:4s} {str(k[2]):8s} {len(COMP[k]):4d} | {statistics.median(COMP[k])/1e3:5.0f}k  ({len(COMP[k])/HOURS[k[0]]:.1f}/h)")
o.append("\nStanding sessions, call after a 5+ min gap: calls | cached share | $ lost to rewrite")
for k in sorted(GAP):
    g = GAP[k]; o.append(f"{k[0]:6s} {k[1]:6s} calls {g[0]:4d} | cached {g[2]/max(1, g[1]):5.1%} | lost ${g[3]:7.2f} (${g[3]/max(1, g[0]):.3f}/call)")
open(os.path.join(HERE, "ctxcheck.out"), "w").write("\n".join(o))
