import json,glob,os,collections
from datetime import datetime
P=os.path.expanduser("~/.claude/projects")
since=datetime.fromisoformat("2026-10-21T00:00").astimezone().timestamp()
R=collections.defaultdict(list)
for f in glob.glob(f"{P}/*team-moot*/*/subagents/**/*.jsonl",recursive=True):
    if os.path.getmtime(f)<since: continue
    mt=f[:-6]+".meta.json"
    at=json.load(open(mt)).get("agentType","") if os.path.exists(mt) else ""
    if not at.startswith("smythe-map"): continue
    ts=[];tok=0;out=0;last=""
    for l in open(f,errors="ignore"):
        try:d=json.loads(l)
        except ValueError:continue
        if d.get("timestamp"): ts.append(datetime.fromisoformat(d["timestamp"].replace("Z","+00:00")).timestamp())
        if d.get("type")=="assistant":
            u=(d.get("message") or {}).get("usage") or {}
            tok+=u.get("input_tokens",0)+u.get("cache_creation_input_tokens",0)+u.get("cache_read_input_tokens",0)+u.get("output_tokens",0); out+=u.get("output_tokens",0)
            for c in (d.get("message") or {}).get("content") or []:
                if isinstance(c,dict) and c.get("type")=="text": last=c["text"]
    if not ts or ts[0]<since: continue
    done=bool(last.strip()) or "Report delivered" in open(f,errors="ignore").read()
    R[at].append((ts[0],(ts[-1]-ts[0])/60,tok,out,done))
for at,v in sorted(R.items()):
    v.sort(); n=len(v); dn=sum(x[4] for x in v)
    md=sorted(x[1] for x in v)[n//2]; mt_=sorted(x[2] for x in v)[n//2]
    print(f"{at:32} runs={n:3} finished={dn:3} median_min={md:5.1f} median_tok={mt_/1000:6.0f}k first={datetime.fromtimestamp(v[0][0]):%H:%M} last={datetime.fromtimestamp(v[-1][0]):%H:%M}")
