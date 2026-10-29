import json, glob, os, re, collections
from datetime import datetime
P=os.path.expanduser("~/.claude/projects")
A=datetime.fromisoformat("2026-10-24T00:18").astimezone().timestamp(); B=datetime.fromisoformat("2026-10-25T02:30").astimezone().timestamp()
V=datetime.fromisoformat("2026-10-25T03:34").astimezone().timestamp(); W=datetime.fromisoformat("2026-10-25T07:04").astimezone().timestamp()
pc=collections.defaultdict(collections.Counter); lead=collections.defaultdict(collections.Counter)
for m in glob.glob(f"{P}/-Users-bob-devlop-team-moot-*/*/subagents/*.meta.json"):
    mt=os.path.getmtime(m)
    if mt<A: continue
    meta=json.load(open(m)); at=meta.get("agentType","")
    kind = "pre" if at.startswith("smythe-opus") or at=="preflight-checker" or at.startswith("smythe-sol") else ("lead" if at.startswith("bilby-coordinate") or at=="request-lead" else None)
    if not kind: continue
    for l in open(m[:-10]+".jsonl", errors="ignore"):
        if "SubagentHandback" not in l or '"tool_use"' not in l: continue
        d=json.loads(l); t=datetime.fromisoformat(d["timestamp"].replace("Z","+00:00")).timestamp()
        per="F" if A<=t<B else ("W" if t>=W else ("V" if t>=V else None))
        if not per: break
        for b in (d.get("message") or {}).get("content") or []:
            if isinstance(b,dict) and b.get("name")=="SubagentHandback":
                msg=json.dumps(b.get("input"))
                if kind=="pre":
                    mm=re.search(r"VERDICT\W{0,6}(GREEN|AMBER|RED)", msg) or re.search(r"\b(GREEN|AMBER|RED)\b", msg)
                    pc[(per,at)][mm.group(1) if mm else "?"]+=1
                else:
                    mm=re.search(r"STATUS\W{0,6}(\w+)", msg)
                    lead[(per,at)][(mm.group(1).lower() if mm else "no-status")]+=1
        break
for k,v in sorted(pc.items()): print("preflight",k,dict(v))
for k,v in sorted(lead.items()): print("lead",k,dict(v.most_common(6)))
