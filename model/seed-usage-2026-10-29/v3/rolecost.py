"""Per role x model x effort run stats (moot + aimodel), from runs.pkl (agg.py). Writes rolecost.out."""
import pickle, os, statistics, collections
HERE = os.path.dirname(os.path.abspath(__file__))
runs = pickle.load(open(os.path.join(HERE, "runs.pkl"), "rb"))
G = collections.defaultdict(list)
for x in runs:
    if x["team"] in ("moot", "aimodel"): G[(x["team"], x["role"], x["model"], x["eff"])].append(x)
o = ["team | role | model | effort : runs, total $, median $/run, p75 $/run, median min, median calls, committed share, verdicts, F-period runs"]
for k, v in sorted(G.items(), key=lambda kv: -sum(r["usd"] for r in kv[1])):
    if len(v) < 5: continue
    u = sorted(r["usd"] for r in v)
    ver = collections.Counter(r["verdict"] for r in v if r["verdict"])
    o.append(f"{' | '.join(map(str, k)):55s}: {len(v):4d}  ${sum(u):7,.0f}  med ${statistics.median(u):6.2f}  p75 ${u[int(.75*(len(u)-1))]:6.2f}  "
             f"min {statistics.median([r['minutes'] for r in v]):6.1f}  calls {statistics.median([r['calls'] for r in v]):5.0f}  "
             f"commit {sum(1 for r in v if r['commits'])/len(v):.2f}  {dict(ver.most_common(4))}  F {sum(1 for r in v if r['period'].startswith('F'))}")
open(os.path.join(HERE, "rolecost.out"), "w").write("\n".join(o[:70]))
