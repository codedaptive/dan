"""Request trees: cost and outcome per delivered request (team-moot, since 10-24 00:18).
A request = a request-lead subagent run plus every descendant run (meta.json parentAgentId). Per request:
lead model/effort, window (slices.csv) and era, lead outcome, $ and tokens by type for the whole tree, wall minutes,
child runs per seat, the model-effort used per seat, coder blocked share, preflight RED, reviewer FAIL/RESCOPE,
and mapper re-runs (more than one mapper run in a request).
Writes reqtree.csv (one row per request) and reqtree.out (summaries by window, by lead pair, by mapper pair, by runner pair).
Run: python3 -I reqtree.py"""
import pickle, os, sys, collections, csv, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of, outcome, handbacks, window_of, wilson, CACHE_FIX, PRO_ONLY, in_incident
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
TEAM = os.environ.get("TEAM", "moot"); SUF = "" if TEAM == "moot" else f"-{TEAM}"
# When each team's sessions first ran with the CTX1 launch settings (1h cache, default compaction).
# forge: moved to v2 at 22:44 on 10-25, and its first v2 launches also carry CTX1, so its era label is "v2+CTX1".
CTX_START = {"moot": (agg.T("2026-10-25T16:09"), "CTX1"), "forge": (agg.T("2026-10-25T22:44"), "v2+CTX1")}
CTX1, CTX_LABEL = CTX_START.get(TEAM, (1e18, "CTX1"))
HB = handbacks()
TY = ["inp", "w5", "w1", "rd", "out"]
runs = {}   # (sid, aid) -> info
for r in recs:
    if "/subagents/" not in r["file"]: continue
    a = agg.attribute(r["file"])
    if a["team"] != TEAM: continue
    cs = [c for c in r["calls"] if c["fam"] and c["t"]]
    if not cs: continue
    usd = [0.0] * 5; tok = [0] * 5
    for c in cs:
        p = agg.price(c["fam"], c["inp"] + c["w5"] + c["w1"] + c["rd"])
        for i, t in enumerate(TY): tok[i] += c[t]; usd[i] += c[t] * p[i] / 1e6
    fam = collections.Counter(c["fam"] for c in cs).most_common(1)[0][0]
    eff = a["agent_eff"] or collections.Counter(c.get("eff") for c in cs).most_common(1)[0][0]
    seat = seat_of(a["agent"]) or a["role"]
    runs[(a["sid"], a["aid"])] = dict(file=r["file"], seat=seat, pair=f"{fam}-{eff}", parent=a["meta"].get("parentAgentId"),
                                     t0=cs[0]["t"], t1=cs[-1]["t"], usd=usd, tok=tok, lane=a["name"],
                                     task=agg.task_name(r.get("first_prompt"), a["meta"].get("description")),
                                     out=outcome(seat, HB.get(r["file"])) if r["file"] in HB else None)
kids = collections.defaultdict(list)
for (sid, aid), x in runs.items():
    if x["parent"]: kids[(sid, x["parent"])].append((sid, aid))
def tree(k):
    st = [k]; out = []
    while st:
        n = st.pop(); out.append(n); st.extend(kids.get(n, []))
    return out
rows = []
for k, x in runs.items():
    if x["seat"] != "request-lead" or x["t0"] < CACHE_FIX or x["out"] is None: continue
    nodes = [runs[n] for n in tree(k) if n in runs]
    usd = [sum(n["usd"][i] for n in nodes) for i in range(5)]; tok = [sum(n["tok"][i] for n in nodes) for i in range(5)]
    by = collections.defaultdict(list)
    for n in nodes[1:]: by[n["seat"]].append(n)
    def pairs(s): return "+".join(sorted({n["pair"] for n in by.get(s, [])}))
    def cnt(s, vals): return sum(1 for n in by.get(s, []) if n["out"] in vals)
    era = "codex-cache-broken" if x["t0"] < CACHE_FIX else ("mixed-plan" if x["t0"] < PRO_ONLY else (CTX_LABEL if x["t0"] >= CTX1 else "pro-only"))
    rows.append(dict(start=agg.datetime.fromtimestamp(x["t0"]).isoformat(timespec="minutes") if hasattr(agg, "datetime") else x["t0"],
                     era=era, window=window_of(x["t0"], "request-lead") if TEAM == "moot" else "", lane=x["lane"], task=x["task"], lead=x["pair"], outcome=x["out"],
                     usd=round(sum(usd), 3), **{f"usd_{t}": round(usd[i], 3) for i, t in enumerate(TY)},
                     **{f"tok_{t}": tok[i] for i, t in enumerate(TY)},
                     wall_min=round((max(n["t1"] for n in nodes) - x["t0"]) / 60, 1), runs=len(nodes),
                     incident=int(TEAM == "moot" and in_incident(x["t0"], max(n["t1"] for n in nodes))),
                     mapper_runs=len(by.get("port-mapper", [])), mapper=pairs("port-mapper"),
                     runner_runs=len(by.get("test-runner", [])), runner=pairs("test-runner"),
                     preflight=pairs("preflight-checker"), preflight_red=cnt("preflight-checker", {"RED"}),
                     coder_runs=len(by.get("port-coder", [])) + len(by.get("mechanical-coder", [])),
                     coder_blocked=cnt("port-coder", {"blocked"}) + cnt("mechanical-coder", {"blocked"}),
                     test_writer_runs=len(by.get("test-writer", [])), test_writer_blocked=cnt("test-writer", {"blocked"}),
                     reviewer=pairs("change-reviewer"), reviewer_stop=cnt("change-reviewer", {"FAIL", "RESCOPE", "RED"}),
                     specialist_runs=len(by.get("specialist", []))))
with open(os.path.join(HERE, f"reqtree{SUF}.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
ALL_ROWS = rows; rows = [r for r in rows if not r['incident']]   # incident requests stay in the csv, out of summaries
def summ(label, rs):
    n = len(rs); done = [r for r in rs if r["outcome"] == "complete"]; ci = wilson(len(done), n)
    usd = sum(r["usd"] for r in rs)
    return (f"{label:34s} n={n:4d} complete {len(done)/n:4.0%} [{ci[0]:.0%}-{ci[1]:.0%}] | $/request {usd/n:6.2f} | $/complete {usd/max(1, len(done)):6.2f} | "
            f"wall {statistics.median(r['wall_min'] for r in rs):5.0f}m | runs {statistics.mean(r['runs'] for r in rs):4.1f} | "
            f"maps {statistics.mean(r['mapper_runs'] for r in rs):3.1f} | coder blocked {sum(r['coder_blocked'] for r in rs)/max(1, sum(r['coder_runs'] for r in rs)):4.0%} | "
            f"read/out/write/inp $ {sum(r['usd_rd'] for r in rs)/n:5.2f}/{sum(r['usd_out'] for r in rs)/n:5.2f}/{sum(r['usd_w5']+r['usd_w1'] for r in rs)/n:5.2f}/{sum(r['usd_inp'] for r in rs)/n:5.2f}")
o = [f"Requests (lead run + descendants), team-{TEAM} since 10-24 00:18. complete = lead STATUS complete; [95% CI]. $ is the whole tree."]
for key, title in (("era", "By era"), ("lead", "By lead pair"), ("mapper", "By mapper pair (pro-only + CTX1)"), ("runner", "By runner pair (pro-only + CTX1)")):
    o.append(f"\n{title}:")
    G = collections.defaultdict(list)
    for r in rows:
        if key in ("mapper", "runner") and r["era"] not in ("pro-only", CTX_LABEL): continue
        G[(r["era"], r[key]) if key == "lead" else r[key] or "(none)"].append(r)
    for g, rs in sorted(G.items(), key=lambda kv: str(kv[0])):
        if len(rs) >= 3: o.append(summ(str(g), rs))
# retries: the same task in the same lane led more than once. Charge every attempt to the task; a task is delivered if any attempt completed.
T = collections.defaultdict(list)
for r in rows:
    if not r["task"].startswith("desc:?"): T[(r["lane"], r["task"])].append(r)
o.append("\nTasks (same lane + task name across attempts), by the lead pair of the LAST attempt: tasks | attempts/task | delivered | $/delivered task (all attempts)")
G = collections.defaultdict(list)
for k, rs in T.items():
    rs.sort(key=lambda r: r["start"]); G[(rs[-1]["era"], rs[-1]["lead"])].append(rs)
for g, ts in sorted(G.items()):
    d = [t for t in ts if any(r["outcome"] == "complete" for r in t)]
    usd = sum(r["usd"] for t in ts for r in t)
    if len(ts) >= 3:
        o.append(f"{str(g):34s} tasks {len(ts):4d} | attempts {statistics.mean(len(t) for t in ts):3.1f} | delivered {len(d)/len(ts):4.0%} | $/delivered {usd/max(1, len(d)):6.2f}")
o.append("\nBy lane (pro-only + CTX1), top 12 by requests:")
L = collections.defaultdict(list)
for r in rows:
    if r["era"] in ("pro-only", CTX_LABEL): L[r["lane"]].append(r)
for lane, rs in sorted(L.items(), key=lambda kv: -len(kv[1]))[:12]:
    o.append(summ(lane[:34], rs))
open(os.path.join(HERE, f"reqtree{SUF}.out"), "w").write("\n".join(o))
