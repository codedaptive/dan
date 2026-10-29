"""Runner agents named -low that ran at max: when, and which parent agent type started them. Writes effortprobe3.out."""
import json, glob, os, collections
P = os.path.expanduser("~/.claude/projects")
HERE = os.path.dirname(os.path.abspath(__file__))
rows = []
for m in glob.glob(f"{P}/-Users-bob-devlop-team-*/*/subagents/*.meta.json"):
    try: meta = json.load(open(m))
    except Exception: continue
    if not (meta.get("agentType") or "").startswith("runner-haiku"): continue
    f = m[:-10] + ".jsonl"
    eff = collections.Counter(); t0 = None; first = None
    for l in open(f, errors="ignore"):
        if '"type":"assistant"' not in l: continue
        d = json.loads(l); eff[d.get("effort")] += 1; t0 = t0 or d.get("timestamp")
    pid = meta.get("parentAgentId"); ptype = "main"
    if pid:
        pm = os.path.join(os.path.dirname(m), f"agent-{pid}.meta.json")
        if os.path.exists(pm): ptype = json.load(open(pm)).get("agentType")
    rows.append((t0 or "", meta["agentType"], eff.most_common(1)[0][0] if eff else None, ptype))
c = collections.Counter((r[1], r[2], r[3]) for r in rows)
o = ["agentType | recorded effort | parent type : runs"] + [f"{k} : {v}" for k, v in c.most_common(30)]
mx = sorted(r[0] for r in rows if r[2] == "max")
o.append(f"\nmax runs: {len(mx)}, first {mx[:1]}, last {mx[-1:]}")
by_day = collections.Counter(r[0][:13] for r in rows if r[2] == "max")
o.append("max by hour: " + str(sorted(by_day.items())[:40]))
open(os.path.join(HERE, "effortprobe3.out"), "w").write("\n".join(o))
