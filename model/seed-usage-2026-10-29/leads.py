import json,glob,os,re,statistics as st,collections
from datetime import datetime
P=os.path.expanduser("~/.claude/projects")
since=datetime.fromisoformat("2026-10-19T23:47").astimezone().timestamp()
cut=datetime.fromisoformat("2026-10-20T17:15").astimezone().timestamp()
R=collections.defaultdict(list); hours=collections.Counter()
for f in glob.glob(f"{P}/*team-moot*/*/subagents/**/*.jsonl",recursive=True):
    if os.path.getmtime(f)<since: continue
    mt=f[:-6]+".meta.json"; at=json.load(open(mt)).get("agentType","") if os.path.exists(mt) else ""
    if not at.startswith("bilby-coordinate"): continue
    t0=t1=None; calls=0; commits=0; last=""
    for l in open(f,errors="ignore"):
        try: d=json.loads(l)
        except: continue
        ts=d.get("timestamp")
        if ts:
            x=datetime.fromisoformat(ts.replace("Z","+00:00")).timestamp(); t0=t0 or x; t1=x
        if d.get("type")=="assistant":
            calls+=1
            for c in (d.get("message") or {}).get("content") or []:
                if isinstance(c,dict) and c.get("type")=="tool_use" and re.search(r"git commit",str((c.get("input") or {}).get("command",""))): commits+=1
                if isinstance(c,dict) and c.get("type")=="text": last=c["text"]
    if not t0 or t0<since: continue
    w="before" if t0<cut else "after"
    v=re.search(r"\b(PASS|FAIL|RED|AMBER|GREEN|BLOCKED|RESCOPE)\b",last[-600:])
    R[(w,at)].append(((t1-t0)/60,calls,commits,v[1] if v else "?"))
    if w=="after": hours[datetime.fromtimestamp(t0).strftime("%H")]+=1
for k,v in sorted(R.items()):
    print(f"{k[0]:6} {k[1]:34} runs {len(v):3}  median min {st.median(x[0] for x in v):5.0f}  calls {st.median(x[1] for x in v):4.0f}  commits/run {sum(x[2] for x in v)/len(v):.1f}  ends {dict(collections.Counter(x[3] for x in v))}")
print("after: lead starts by local hour", dict(sorted(hours.items())))
