import json, glob, os, collections, re
from datetime import datetime
P=os.path.expanduser("~/.claude/projects")
since=datetime(2026,10,16,5,0).astimezone().timestamp()
R=collections.defaultdict(lambda: collections.Counter()); seen=set()
STAFF={"Nagatha","Kong","Perkins","Designer-Moot"}
def role_of(team,name,kind):
    if kind!="session": return kind
    if name=="orc": return f"{team}:orc"
    if name in STAFF: return f"staff:{name}"
    return f"{team}:lane-session"
def fam(at):
    return re.sub(r"-(opus|haiku|sonnet)-5-5-[a-z]+$","",at) if at else "?"
for team in ("moot","bench","aimodel"):
    for name,v in json.load(open(f"/Users/bob/devlop/team-{team}/team/sessions.json")).items():
        for sid in [v["id"],*v.get("previous",[])]:
            fl=[(f,"session") for f in glob.glob(f"{P}/*/{sid}.jsonl")]
            for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl",recursive=True):
                mt=f[:-6]+".meta.json"; at=json.load(open(mt)).get("agentType","?") if os.path.exists(mt) else "?"
                fl.append((f,fam(at)))
            for f,kind in fl:
                if not os.path.exists(f) or os.path.getmtime(f)<since: continue
                for line in open(f,errors="ignore"):
                    if '"usage"' not in line: continue
                    d=json.loads(line); m=d.get("message") or {}
                    u=m.get("usage") if isinstance(m,dict) else None
                    if not u or d.get("type")!="assistant" or m.get("id") in seen: continue
                    seen.add(m.get("id"))
                    if datetime.fromisoformat(d["timestamp"].replace("Z","+00:00")).timestamp()<since: continue
                    mdl=(m.get("model") or "?").replace("claude-","")
                    if mdl=="<synthetic>": continue
                    cc=u.get("cache_creation") or {}
                    w5=cc.get("ephemeral_5m_input_tokens",0); w1=cc.get("ephemeral_1h_input_tokens",0)
                    if not cc: w5=u.get("cache_creation_input_tokens",0)
                    r=role_of(team,name,kind); k=(r,mdl)
                    R[k]["calls"]+=1; R[k]["in"]+=u.get("input_tokens",0); R[k]["w5"]+=w5; R[k]["w1"]+=w1
                    R[k]["cr"]+=u.get("cache_read_input_tokens",0); R[k]["out"]+=u.get("output_tokens",0)
json.dump({f"{a}|{b}":dict(v) for (a,b),v in R.items()}, open(os.path.expanduser("~/devlop/codeteam/scratchpad/usage/ladder.json"),"w"))
print("done", len(R))
