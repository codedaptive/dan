"""v3 roster review: V (from 10-25 03:34) against F (10-24 00:18 to 10-25 02:30), moot.
Per hour: $ by role group, lanes active, calls. Per role x served model in V: runs, $/run, min/run, sec/call.
Writes vreview.out."""
import pickle, os, sys, collections, statistics, json
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
V0 = agg.T(os.environ.get("V0", "2026-10-25T03:34")); F0 = agg.T("2026-10-24T00:18"); F1 = agg.T("2026-10-25T02:30")
H = collections.defaultdict(lambda: collections.defaultdict(float)); lanes = collections.defaultdict(set)
RM = collections.defaultdict(list); seen = set()
def group(role):
    if role in ("zone-coordinator", "zone-coordinator (tooling)"): return "lanes"
    if role in ("orchestrator", "designer") or "(" in role: return "staff"
    return "workers"
for r in recs:
    a = agg.attribute(r["file"])
    if a["team"] != "moot": continue
    cs = [c for c in r["calls"] if c["fam"] and c["id"] not in seen and c["t"] >= F0]
    for c in cs: seen.add(c["id"])
    if not cs: continue
    usd_run = 0.0
    for c in cs:
        pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; p = agg.price(c["fam"], pr)
        usd = (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6
        usd_run += usd
        h = datetime.fromtimestamp(c["t"]).strftime("%m-%d %H")
        g = group(a["role"]); H[h][g] += usd; H[h]["all"] += usd; H[h]["calls"] += 1
        H[h]["tok"] += pr + c["out"]
        if a["kind"] == "main" and g == "lanes": lanes[h].add(a["name"])
    if a["kind"] == "sub" and cs[0]["t"] >= V0:
        fam = collections.Counter(c["fam"] for c in cs).most_common(1)[0][0]
        mins = (cs[-1]["t"] - cs[0]["t"]) / 60
        RM[(a["role"], fam)].append(dict(usd=usd_run, mins=mins, calls=len(cs), spc=mins * 60 / max(len(cs), 1),
                                         tok=sum(c["inp"] + c["w5"] + c["w1"] + c["rd"] + c["out"] for c in cs)))
o = ["HOURLY moot (API-equivalent $): hour | all | lanes | staff | workers | calls | tokens M | lanes active"]
for h in sorted(H):
    v = H[h]
    o.append(f"{h} | {v['all']:6.0f} | {v['lanes']:5.0f} | {v['staff']:5.0f} | {v['workers']:6.0f} | {v['calls']:5.0f} | {v['tok']/1e6:6.1f} | {len(lanes[h])}")
o.append("\nV runs by role x served model: runs | $ total | $/run med | min/run med | sec/call med | tokens/run med M")
for k, v in sorted(RM.items(), key=lambda kv: -sum(x["usd"] for x in kv[1])):
    med = lambda key: statistics.median([x[key] for x in v])
    o.append(f"{k[0]:28s} {k[1]:6s} {len(v):4d} | ${sum(x['usd'] for x in v):6.1f} | {med('usd'):5.2f} | {med('mins'):5.1f} | {med('spc'):5.1f} | {med('tok')/1e6:5.2f}")
open(os.path.join(HERE, "vreview.out"), "w").write("\n".join(o))
