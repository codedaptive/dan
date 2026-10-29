"""What do Sol parents put in the Agent tool call when they start a runner? Keys and effort/model values,
split by whether that runner ran at max. Writes effortprobe4.out."""
import json, glob, os, collections
P = os.path.expanduser("~/.claude/projects")
HERE = os.path.dirname(os.path.abspath(__file__))
keys = collections.Counter(); vals = collections.Counter(); n = 0
for m in glob.glob(f"{P}/-Users-bob-devlop-team-*/*/subagents/*.meta.json"):
    try: meta = json.load(open(m))
    except Exception: continue
    if not (meta.get("agentType") or "").startswith("runner-haiku"): continue
    pid = meta.get("parentAgentId"); tuid = meta.get("toolUseId")
    if not pid or not tuid: continue
    pf = os.path.join(os.path.dirname(m), f"agent-{pid}.jsonl")
    pm = pf[:-6] + ".meta.json"
    if not os.path.exists(pm) or not json.load(open(pm)).get("agentType", "").startswith("bilby-sol"): continue
    f = m[:-10] + ".jsonl"; eff = None
    for l in open(f, errors="ignore"):
        if '"type":"assistant"' in l: eff = json.loads(l).get("effort"); break
    for l in open(pf, errors="ignore"):
        if tuid not in l or '"tool_use"' not in l: continue
        d = json.loads(l)
        for b in (d.get("message") or {}).get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("id") == tuid:
                inp = b.get("input") or {}
                for k in inp: keys[(eff, k)] += 1
                vals[(eff, "model=" + str(inp.get("model")), "effort=" + str(inp.get("effort")), "bg=" + str(inp.get("run_in_background")))] += 1
                wi = d.get("wireToolInputs")
                if wi and n < 3: vals[(eff, "wire=" + json.dumps(wi)[:200])] += 1; n += 1
        break
o = ["(runner effort, Agent input key): count"] + [f"{k}: {v}" for k, v in keys.most_common(30)]
o += ["", "values:"] + [f"{k}: {v}" for k, v in vals.most_common(20)]
open(os.path.join(HERE, "effortprobe4.out"), "w").write("\n".join(o))
