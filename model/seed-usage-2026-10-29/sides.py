import json,glob,os,re,statistics as st,collections
from datetime import datetime
P=os.path.expanduser("~/.claude/projects")
since=datetime.fromisoformat("2026-10-19T12:00").astimezone().timestamp()
R=collections.defaultdict(list)
for f in glob.glob(f"{P}/*team-moot*/*/subagents/**/*.jsonl",recursive=True):
    if os.path.getmtime(f)<since: continue
    mt=f[:-6]+".meta.json"
    at=json.load(open(mt)).get("agentType","") if os.path.exists(mt) else ""
    if not re.match(r"bilby-(sol|sonnet|opus|haiku)-",at): continue
    msgs={}; t0=t1=None; edits=0
    for l in open(f,errors="ignore"):
        try: d=json.loads(l)
        except: continue
        ts=d.get("timestamp")
        if ts:
            x=datetime.fromisoformat(ts.replace("Z","+00:00")).timestamp(); t0=t0 or x; t1=x
        m=d.get("message") or {}; u=m.get("usage")
        if d.get("type")!="assistant" or not u: continue
        for c in m.get("content") or []:
            if isinstance(c,dict) and c.get("type")=="tool_use" and c.get("name") in("Edit","Write","MultiEdit"): edits+=1
        k=m.get("id"); o=msgs.get(k)
        if o is None or u.get("output_tokens",0)>o.get("output_tokens",0): msgs[k]=u
    calls=len(msgs); prompt=out=w=rd=0
    for u in msgs.values():
        cc=u.get("cache_creation_input_tokens",0) or 0; rd_=u.get("cache_read_input_tokens",0); inp=u.get("input_tokens",0)
        prompt+=inp+cc+rd_; out+=u.get("output_tokens",0); w+=cc; rd+=rd_
    if calls<3: continue
    p={"sonnet":3,"opus":5,"haiku":1}.get(at.split("-")[1])
    cost=p*((prompt-w-rd)+1.25*w+0.1*rd+5*out)/1e6 if p else None
    R[at].append((calls,prompt,out,(t1-t0)/60 if t0 else 0,cost,edits))
print(f"{'coder':24}{'runs':>5}{'calls':>7}{'prompt M':>9}{'out k':>7}{'min':>6}{'edits':>6}{'cost':>7}  (medians)")
for at,v in sorted(R.items()):
    med=lambda i: st.median([x[i] for x in v if x[i] is not None]) if any(x[i] is not None for x in v) else 0
    print(f"{at:24}{len(v):>5}{med(0):>7.0f}{med(1)/1e6:>9.2f}{med(2)/1e3:>7.1f}{med(3):>6.0f}{med(5):>6.0f}{med(4):>7.2f}")
