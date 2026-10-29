"""(1) Every '/effort' command run in team sessions since 10-18 (when, where, what it set).
(2) Subagents: does the effort recorded on each turn match the effort in the agent's name? Per model family.
(3) Main sessions: recorded effort vs the effort in the launch script, per session file. Writes effortprobe2.out."""
import json, glob, os, re, collections, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from spend import fam as spend_fam
P = os.path.expanduser("~/.claude/projects")
HERE = os.path.dirname(os.path.abspath(__file__))
START = agg.T("2026-10-18T16:57")
cmds = []; sub = collections.defaultdict(collections.Counter); main = []
for f in glob.glob(f"{P}/-Users-bob-devlop-team-*/*.jsonl") + glob.glob(f"{P}/-Users-bob-devlop-team-*/*/subagents/*.jsonl"):
    if os.path.getmtime(f) < START: continue
    a = agg.attribute(f)
    eff = collections.Counter(); fam = collections.Counter()
    for l in open(f, errors="ignore"):
        if "Set effort level" in l:
            m = re.search(r"Set effort level to (\w+)[^<\"]*", l)
            try: ts = json.loads(l).get("timestamp")
            except ValueError: ts = "?"
            cmds.append((ts, a["team"], a["name"], m.group(0)[:90] if m else "?"))
        if '"type":"assistant"' in l and '"effort"' in l:
            try: d = json.loads(l)
            except ValueError: continue
            e = d.get("effort")
            if e: eff[e] += 1
            fam[spend_fam((d.get("message") or {}).get("model")) or "?"] += 1
    if not eff: continue
    fm = fam.most_common(1)[0][0]
    if a["kind"] == "sub" and a["agent_eff"]:
        k = "match" if eff.most_common(1)[0][0] == a["agent_eff"] else f"name {a['agent_eff']} ran {eff.most_common(1)[0][0]}"
        sub[fm][k] += 1
    elif a["kind"] == "main":
        main.append((a["team"], a["name"], os.path.basename(f)[:8], dict(eff)))
o = ["(1) /effort commands in team sessions:"] + [f"  {c}" for c in sorted(cmds, key=lambda c: str(c[0]))]
o.append("\n(2) subagent: agent-name effort vs recorded per-turn effort (files), by model family:")
for fm, c in sub.items(): o.append(f"  {fm}: {dict(c.most_common(8))}")
o.append("\n(3) main sessions: recorded effort per session file:")
for m in sorted(main, key=str): o.append(f"  {m}")
open(os.path.join(HERE, "effortprobe2.out"), "w").write("\n".join(o))
