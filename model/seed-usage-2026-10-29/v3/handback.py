"""Since the relaunch: every v3 agent that called SubagentHandback, with its report text. Writes handback.out."""
import json, glob, os
from datetime import datetime
P = os.path.expanduser("~/.claude/projects")
HERE = os.path.dirname(os.path.abspath(__file__))
T0 = datetime.fromisoformat("2026-10-25T07:04").astimezone().timestamp()
out = []
for m in sorted(glob.glob(f"{P}/-Users-bob-devlop-team-moot-*/*/subagents/*.meta.json"), key=os.path.getmtime):
    if os.path.getmtime(m) < T0: continue
    meta = json.load(open(m)); at = meta.get("agentType", "")
    n = 0
    for l in open(m[:-10] + ".jsonl", errors="ignore"):
        if '"type":"assistant"' not in l: continue
        d = json.loads(l); n += 1
        for b in (d.get("message") or {}).get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "SubagentHandback":
                out.append(f"### {at} | {meta.get('description')} | after {n} calls | {d.get('timestamp')}\n{json.dumps(b.get('input'))[:1400]}\n")
open(os.path.join(HERE, "handback.out"), "w").write("\n".join(out))
