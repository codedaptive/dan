import json, glob, os, collections
from datetime import datetime, timezone, timedelta
P=os.path.expanduser("~/.claude/projects")
since=datetime.now(timezone.utc)-timedelta(hours=14)
W=collections.Counter(); C=collections.Counter(); seen=set(); H=collections.Counter()
for team in ("moot","bench","aimodel"):
    for name,v in json.load(open(f"/Users/bob/devlop/team-{team}/team/sessions.json")).items():
        for sid in [v["id"],*v.get("previous",[])]:
            fl=[(f,"main") for f in glob.glob(f"{P}/*/{sid}.jsonl")]+[(f,"sub") for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl",recursive=True)]
            for f,k in fl:
                if not os.path.exists(f) or datetime.fromtimestamp(os.path.getmtime(f),timezone.utc)<since: continue
                for line in open(f,errors="ignore"):
                    if '"usage"' not in line: continue
                    d=json.loads(line); m=d.get("message") or {}
                    u=m.get("usage") if isinstance(m,dict) else None
                    if not u or d.get("type")!="assistant" or m.get("id") in seen: continue
                    seen.add(m.get("id"))
                    ts=datetime.fromisoformat(d["timestamp"].replace("Z","+00:00"))
                    if ts<since: continue
                    cc=u.get("cache_creation") or {}
                    c=(u.get("input_tokens",0)+1.25*cc.get("ephemeral_5m_input_tokens",0)+2*cc.get("ephemeral_1h_input_tokens",0)+0.1*u.get("cache_read_input_tokens",0)+5*u.get("output_tokens",0))/1e6
                    key=(team,name,k); W[key]+=c; C[key]+=1; H[ts.astimezone().strftime("%H")]+=c
tot=sum(W.values()); print(f"last 14h total {tot:.1f}")
print("by hour:", {h:round(H[h],1) for h in sorted(H)})
for k,v in W.most_common(15): print(f"  {v:6.1f} {100*v/tot:4.1f}% calls={C[k]:5} {k}")
