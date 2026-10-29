import json,glob,os,re,statistics as st,collections
from datetime import datetime
os.chdir(os.path.expanduser("~/.claude/projects"))
A=datetime.fromisoformat("2026-10-19T23:47").astimezone().timestamp()
def at(f):
    m=f[:-6]+".meta.json"
    return json.load(open(m)).get("agentType","") if os.path.exists(m) else ""
R=collections.defaultdict(list)
for f in glob.glob("*team-moot*/*/subagents/**/*.jsonl",recursive=True):
    if os.path.getmtime(f)<A or not at(f).startswith("smythe-") or at(f).startswith("smythe-map"): continue
    calls={}
    for l in open(f,errors="ignore"):
        try: d=json.loads(l)
        except: continue
        c=(d.get("message") or {}).get("content")
        if not isinstance(c,list): continue
        for x in c:
            if not isinstance(x,dict): continue
            if x.get("type")=="tool_use" and x.get("name") in("Agent","Task"):
                st_=(x.get("input") or {}).get("subagent_type","")
                if st_.startswith("smythe-map"): calls[x["id"]]=st_
            if x.get("type")=="tool_result" and x.get("tool_use_id") in calls:
                txt=json.dumps(x.get("content"))
                body=re.sub(r"agentId:.*","",txt)
                R[calls[x["tool_use_id"]]].append((len(body), len(re.findall(r"\.(?:swift|rs):\d+",body)), bool(re.search(r"Async agent launched|running in the background",body))))
for k,v in sorted(R.items()):
    real=[x for x in v if not x[2]]
    print(f"{k:30} returns {len(v):3}  background launches {sum(x[2] for x in v):3}  median chars {st.median([x[0] for x in real]) if real else 0:6.0f}  median file:line cites {st.median([x[1] for x in real]) if real else 0:4.0f}  under 300 chars {sum(1 for x in real if x[0]<300)}")
