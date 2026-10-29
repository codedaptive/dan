"""Ground truth for every seat: what the team actually landed, not what the lead said.
Stages per task (lane + task name, all attempts; reqtree.csv; pro-only + CTX1; stall excluded):
  SAID       the lead of some attempt reported STATUS complete
  PUSHED     the lane pushed that feature to exchange (team general.log '<lane> pushed feature <name> to exchange';
             a trailing -<n> rework suffix is ignored on both sides), at or after the task's first attempt
  INTEGRATED the feature is in a Nagatha integration push ('integration <sha> features a, b, ...') made after it was pushed
Per seat and model-effort pair (a task counts for every pair that worked on it, in any attempt): tasks, SAID, PUSHED,
INTEGRATED (of tasks pushed before the latest integration push), team $ per pushed task (all attempts, whole tree).
Seats other than the lead are confounded with the lead pair and the time of day; read them as a guide only.
Run: python3 -I delivered.py -> delivered.out"""
import csv, re, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
def base(n): return re.sub(r"-\d+$", "", (n or "").strip()).lower()
push = collections.defaultdict(list); integ = []   # (lane, base) -> [t]; [(t, {bases})]
for l in open(os.path.expanduser("~/devlop/team-moot/team/general.log"), errors="ignore"):
    m = re.match(r"^(\d{4}-\d\d-\d\d \d\d:\d\d) \| (?:Coord-)?([\w.-]+) \| PUSHED .*pushed feature ([^ ]+) to exchange", l)
    if m: push[(m[2], base(m[3]))].append(agg.T(m[1].replace(" ", "T"))); continue
    m = re.match(r"^(\d{4}-\d\d-\d\d \d\d:\d\d) \| Nagatha \| PUSHED [^|]*\| integration [0-9a-f]+ features (.*)$", l)
    if m: integ.append((agg.T(m[1].replace(" ", "T")), {base(x.split(":")[0]) for x in m[2].split(",")}))
last_integ = max((t for t, _ in integ), default=0)
rows = [r for r in csv.DictReader(open(os.path.join(HERE, "reqtree.csv")))
        if r["era"] in ("pro-only", "CTX1") and r.get("incident", "0") != "1" and not r["task"].startswith("desc:")]
T = collections.defaultdict(list)
for r in rows: T[(r["lane"], r["task"])].append(r)
SEATS = [("lead", "request-lead"), ("preflight", "preflight-checker"), ("mapper", "port-mapper"), ("runner", "test-runner"), ("reviewer", "change-reviewer")]
G = collections.defaultdict(collections.Counter); U = collections.defaultdict(float)
fresh = agg.NOW - 3 * 3600; held = collections.Counter(); TASKS = []
for (lane, task), rs in T.items():
    rs.sort(key=lambda r: r["start"]); first = agg.T(rs[0]["start"])
    said = any(r["outcome"] == "complete" for r in rs)
    pts = [t for t in push.get((lane, base(task)), []) if t >= first - 600]
    pushed = bool(pts)
    can_integ = pushed and min(pts) < last_integ
    integrated = can_integ and any(t >= min(pts) and base(task) in s for t, s in integ)
    usd = sum(float(r["usd"]) for r in rs)
    if not (not pushed and agg.T(rs[-1]["start"]) >= fresh):
        TASKS.append(dict(lane=lane, lead=f"{rs[-1]['lead']} ({rs[-1]['era']})", y=int(pushed),
                          pairs={col: ({f"{rs[-1]['lead']} ({rs[-1]['era']})"} if col == "lead" else {p for r in rs for p in r[col].split("+") if p}) for col, _ in SEATS}))
    for col, seat in SEATS:
        pairs = {p for r in rs for p in (r[col] if col != "lead" else r["lead"]).split("+") if p}
        if col == "lead": pairs = {f"{rs[-1]['lead']} ({rs[-1]['era']})"}
        for p in pairs:
            if not pushed and agg.T(rs[-1]["start"]) >= fresh: held[(seat, p)] += 1; continue
            g = G[(seat, p)]; g["tasks"] += 1; g["said"] += said; g["pushed"] += pushed
            g["can_integ"] += can_integ; g["integrated"] += integrated; g["said_not_pushed"] += said and not pushed
            U[(seat, p)] += usd
o = [f"What landed. Tasks = lane+task across attempts (pro-only + CTX1, stall excluded). Exchange pushes and Nagatha integration pushes from general.log; latest integration push {agg.datetime.fromtimestamp(last_integ):%m-%d %H:%M}.",
     "seat / pair: tasks | lead said complete | pushed to exchange | integrated (of pushed before the integration push) | said complete, not pushed | team $ per pushed task | tasks <3h old not yet pushed (left out)"]
cur = None
for (seat, p), g in sorted(G.items()):
    if g["tasks"] < 3: continue
    if seat != cur: o.append(f"\n{seat}"); cur = seat
    ci = f"{g['integrated']}/{g['can_integ']}" if g["can_integ"] else "-"
    o.append(f"  {p:28s} tasks {g['tasks']:4d} | said {g['said']/g['tasks']:4.0%} | pushed {g['pushed']/g['tasks']:4.0%} | integrated {ci:>7s} | said-not-pushed {g['said_not_pushed']:3d} | ${U[(seat, p)]/max(1, g['pushed']):6.2f}/pushed | recent {held[(seat, p)]}")
# Adjusted: observed pushed vs expected. Leads: expected from each task's lane rate (lane mix). Other seats: expected from
# each task's lead-pair rate (the lead they worked under). O/E > 1: their tasks landed more often than the baseline predicts.
def rate(key):
    c = collections.defaultdict(lambda: [0, 0])
    for t in TASKS: c[key(t)][0] += t["y"]; c[key(t)][1] += 1
    return {k: v[0] / v[1] for k, v in c.items()}
lane_r = rate(lambda t: t["lane"]); lead_r = rate(lambda t: t["lead"])
o.append("\nAdjusted (observed pushed / expected). Leads: expected from their lanes' pushed rates. Other seats: expected from their leads' pushed rates.")
cur = None
for col, seat in SEATS:
    A = collections.defaultdict(lambda: [0, 0.0, 0])
    for t in TASKS:
        for p in t["pairs"][col]:
            a = A[p]; a[0] += t["y"]; a[1] += lane_r[t["lane"]] if col == "lead" else lead_r[t["lead"]]; a[2] += 1
    o.append(f"\n{seat} (expected from {'lane' if col == 'lead' else 'lead pair'})")
    for p, (ob, ex, n) in sorted(A.items(), key=lambda kv: -kv[1][0] / max(kv[1][1], 1e-9)):
        if n >= 5: o.append(f"  {p:28s} n {n:4d} | pushed {ob:3d} vs expected {ex:5.1f} | O/E {ob/max(ex, 1e-9):4.2f}")
o.insert(2, "NOTE: no sweep-period work has been integrated yet. Nagatha's only integration push since 10-24 (10-26 08:20) was the frozen R-291 set of features pushed 10-14..10-23, so the integrated column is 0 for everything here.")
open(os.path.join(HERE, "delivered.out"), "w").write("\n".join(o))
