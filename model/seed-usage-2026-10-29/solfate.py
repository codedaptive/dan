import json,glob,os,re,collections
from datetime import datetime
P=os.path.expanduser("~/.claude/projects"); TEAM="/Users/bob/devlop/team-moot/team"
cut=datetime.fromisoformat("2026-10-19T23:47").astimezone().timestamp()
R=collections.Counter(); ex=collections.defaultdict(list); hours=collections.Counter()
for name,v in json.load(open(f"{TEAM}/sessions.json")).items():
    for sid in [v["id"],*v.get("previous",[])]:
        for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl",recursive=True):
            if os.path.getmtime(f)<cut: continue
            mt=f[:-6]+".meta.json"
            at=json.load(open(mt)).get("agentType","") if os.path.exists(mt) else ""
            m=re.match(r"bilby-(opus|sonnet|haiku|sol)-",at)
            if not m: continue
            lines=open(f,errors="ignore").read().splitlines()
            first=None; text=""; calls=0; err=""
            for l in lines:
                try: d=json.loads(l)
                except: continue
                if first is None and d.get("timestamp"): first=d["timestamp"]
                if d.get("type")=="assistant":
                    calls+=1
                    for x in (d.get("message") or {}).get("content") or []:
                        if isinstance(x,dict) and x.get("type")=="text": text=x["text"]
                    if d.get("isApiErrorMessage") or (d.get("message") or {}).get("model")=="<synthetic>": err=text[:140]
            if first and datetime.fromisoformat(first.replace("Z","+00:00")).timestamp()<cut: continue
            fate="api-error" if err else ("tiny" if calls<=2 else "ran")
            R[(m[1],fate)]+=1
            if first: hours[(m[1],first[11:13])]+=1
            if err and len(ex[m[1]])<4: ex[m[1]].append(err)
for k in sorted(R): print(k,R[k])
for k,v in ex.items(): print(k,"errors:",*v,sep="\n  ")
print("spawns by UTC hour:")
for mdl in ("sol","opus"): print(mdl," ".join(f"{h}:{hours[(mdl,h)]}" for h in sorted({h for (m2,h) in hours if m2==mdl})))
