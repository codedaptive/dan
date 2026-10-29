"""Per role x model x effort (subagent runs, moot+aimodel): median tokens/run, output tokens/run, minutes/run,
seconds per call, $/run (all periods and F only). Writes tokrate.out."""
import pickle, os, sys, collections, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
HERE = os.path.dirname(os.path.abspath(__file__))
recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
F0 = agg.T(os.environ.get("CUTOFF", "2026-10-24T00:18"))  # CUTOFF=2026-10-25T14:00 -> the "F" column = runs after that time
G = collections.defaultdict(list); seen = set()
for r in recs:
    if "/subagents/" not in r["file"]: continue
    a = agg.attribute(r["file"])
    if a["team"] not in ("moot", "aimodel"): continue
    cs = [c for c in r["calls"] if c["fam"] and c["id"] not in seen]
    for c in cs: seen.add(c["id"])
    if len(cs) < 2: continue
    fam = collections.Counter(c["fam"] for c in cs).most_common(1)[0][0]
    eff = a["agent_eff"] or collections.Counter(c["eff"] for c in cs).most_common(1)[0][0] or "?"
    tok = sum(c["inp"] + c["w5"] + c["w1"] + c["rd"] + c["out"] for c in cs); out = sum(c["out"] for c in cs)
    usd = 0.0
    for c in cs:
        pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; p = agg.price(c["fam"], pr)
        usd += (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6
    mins = (cs[-1]["t"] - cs[0]["t"]) / 60
    G[(a["role"], fam, eff)].append(dict(tok=tok, out=out, usd=usd, mins=mins, calls=len(cs), spc=mins * 60 / len(cs), F=cs[0]["t"] >= F0))
med = lambda xs: statistics.median(xs) if xs else float("nan")
o = ["role | model effort : runs (F) | tokens/run M | output/run k | minutes/run | sec/call | $/run all | $/run F"]
for k, v in sorted(G.items()):
    if len(v) < 5: continue
    f = [x for x in v if x["F"]]
    o.append(f"{k[0][:24]:24s} {k[1]}-{k[2]:7s}: {len(v):4d} ({len(f):3d}) | {med([x['tok'] for x in v])/1e6:5.2f} | {med([x['out'] for x in v])/1e3:6.1f} | {med([x['mins'] for x in v]):6.1f} | {med([x['spc'] for x in v]):5.1f} | {med([x['usd'] for x in v]):5.2f} | {med([x['usd'] for x in f]):5.2f}"
             f" || after cutoff: min {med([x['mins'] for x in f]):6.1f} sec/call {med([x['spc'] for x in f]):5.1f} tok {med([x['tok'] for x in f])/1e6:5.2f}M")
open(os.path.join(HERE, "tokrate.out"), "w").write("\n".join(o))
