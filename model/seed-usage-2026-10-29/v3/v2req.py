"""Requests, v1 (CTX1, 10-25 16:12-23:13) vs v2 (10-27 20:34-now): lead outcome, pushed to exchange, $ and wall time.
Run after reqtree.py: python3 -I v2req.py -> v2req.out"""
import csv, statistics, re, collections, os
HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "reqtree.csv"))))
push = collections.defaultdict(list)
for l in open(os.path.expanduser("~/devlop/team-moot/team/general.log"), errors="ignore"):
    m = re.match(r"^(\d{4}-\d\d-\d\d \d\d:\d\d) \| (?:Coord-)?([\w.-]+) \| PUSHED .*pushed feature ([^ ]+) to exchange", l)
    if m: push[(m[2], re.sub(r"-\d+$", "", m[3]).lower())].append(m[1].replace(" ", "T"))
o = []
for name, a, b in [("v1 CTX1 10-25 16:12-23:13 (7.0 h)", "2026-10-25T16:12", "2026-10-25T23:13"), ("v2 10-27 20:34-now", "2026-10-27T20:34", "2099")]:
    rs = [r for r in rows if a <= r["start"] < b and r.get("incident", "0") != "1"]; n = len(rs)
    if not n: o.append(f"{name}: no requests"); continue
    done = [r for r in rs if r["outcome"] == "complete"]
    pushed = [r for r in rs if any(t >= r["start"][:16] for t in push.get((r["lane"], re.sub(r"-\d+$", "", r["task"]).lower()), []))]
    usd = sum(float(r["usd"]) for r in rs)
    o.append(f"{name}: requests {n} | lead complete {len(done)} ({len(done)/n:.0%}) | pushed {len(pushed)} ({len(pushed)/n:.0%}) | $/request {usd/n:.2f} | "
             f"$/complete {usd/max(1, len(done)):.2f} | $/pushed {usd/max(1, len(pushed)):.2f} | median wall {statistics.median(float(r['wall_min']) for r in rs):.0f}m | "
             f"runs/request {statistics.mean(int(r['runs']) for r in rs):.1f} | coder blocked {sum(int(r['coder_blocked']) for r in rs)}/{sum(int(r['coder_runs']) for r in rs)} | "
             f"reviewer stop {sum(int(r['reviewer_stop']) for r in rs)} | preflight RED {sum(int(r['preflight_red']) for r in rs)} | lead pairs {dict(collections.Counter(r['lead'] for r in rs))}")
    o.append("   outcomes: " + str(dict(collections.Counter(r["outcome"] for r in rs))))
open(os.path.join(HERE, "v2req.out"), "w").write("\n".join(o))
