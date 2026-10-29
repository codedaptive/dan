"""For each agent-effort-guard refusal: which agent made the call, did it retry without the fields,
and how did it end (its handback status)? Writes guardprobe.out."""
import json, glob, os, re
P = os.path.expanduser("~/.claude/projects")
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.expanduser("~/devlop/codeteam/scratchpad/usage/agent-effort-guard.log")
out = []
for line in open(LOG):
    e = json.loads(line); sid = e["session"]
    for f in glob.glob(f"{P}/*/{sid}/subagents/*.jsonl"):
        txt = open(f, errors="ignore").read()
        if '"effort": "max"' not in txt and '"effort":"max"' not in txt: continue
        meta = json.load(open(f[:-6] + ".meta.json")) if os.path.exists(f[:-6] + ".meta.json") else {}
        calls = []; status = None
        for l in txt.splitlines():
            if '"tool_use"' not in l: continue
            d = json.loads(l)
            for b in (d.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    if b.get("name") in ("Agent", "Task") and "runner" in str((b.get("input") or {}).get("subagent_type", "")) + str((b.get("input") or {}).get("subagent_type", "")) or (b.get("name") in ("Agent", "Task") and (b.get("input") or {}).get("subagent_type") == "test-runner"):
                        calls.append((d.get("timestamp", "")[11:19], {k: (b["input"].get(k)) for k in ("effort", "model")}))
                    if b.get("name") == "SubagentHandback":
                        m = re.search(r"STATUS\W{0,6}([^\n\\]{0,90})", json.dumps(b.get("input")))
                        status = m.group(1) if m else json.dumps(b.get("input"))[:90]
        if calls:
            out.append(f"{e['t']} | {meta.get('agentType')} | {meta.get('description')} | runner starts: {calls} | ended: {status}")
open(os.path.join(HERE, "guardprobe.out"), "w").write("\n".join(out))
