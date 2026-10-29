"""Port-mapper quality: Luna 6 max (Codex window) against Haiku/Opus mappers (Claude window)."""
import json,glob,os,re,statistics as st,collections
from datetime import datetime
P=os.path.expanduser("~/.claude/projects")
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
A,C=T("2026-10-19T23:47"),T("2026-10-20T17:15")
runs=collections.defaultdict(list)
for f in glob.glob(f"{P}/*team-moot*/*/subagents/**/*.jsonl",recursive=True):
    if os.path.getmtime(f)<A: continue
    mt=f[:-6]+".meta.json"; at=json.load(open(mt)).get("agentType","") if os.path.exists(mt) else ""
    if not at.startswith("smythe-map"): continue
    t0=t1=None; calls=0; last=""; err=False; tools=0
    for l in open(f,errors="ignore"):
        try: d=json.loads(l)
        except: continue
        ts=d.get("timestamp")
        if ts:
            x=datetime.fromisoformat(ts.replace("Z","+00:00")).timestamp(); t0=t0 or x; t1=x
        if d.get("type")=="assistant":
            calls+=1
            m=d.get("message") or {}
            if m.get("model")=="<synthetic>": err=True
            for c in m.get("content") or []:
                if isinstance(c,dict) and c.get("type")=="text" and c["text"].strip(): last=c["text"]
                if isinstance(c,dict) and c.get("type")=="tool_use": tools+=1
    if not t0 or t0<A: continue
    cites=len(re.findall(r"[\w/.-]+\.(?:swift|rs):\d+",last))
    runs[at].append(dict(min=(t1-t0)/60,calls=calls,tools=tools,chars=len(last),cites=cites,err=err,empty=len(last)<200))
for at,v in sorted(runs.items()):
    print(f"{at:30} runs {len(v):3}  median min {st.median(x['min'] for x in v):5.1f}  tool calls {st.median(x['tools'] for x in v):4.0f}  report chars {st.median(x['chars'] for x in v):6.0f}  file:line cites {st.median(x['cites'] for x in v):4.0f}  empty/failed {sum(x['empty'] or x['err'] for x in v)}")
# What pre-flight said about the maps it got (Codex window)
notes=collections.Counter()
for f in glob.glob(f"{P}/*team-moot*/*/subagents/**/*.jsonl",recursive=True):
    if os.path.getmtime(f)<C: continue
    mt=f[:-6]+".meta.json"; at=json.load(open(mt)).get("agentType","") if os.path.exists(mt) else ""
    if not at.startswith("smythe-") or at.startswith("smythe-map"): continue
    txt=open(f,errors="ignore").read()
    for k,p in (("map wrong/corrected",r"map(?:per)?[^.\n]{0,60}(?:wrong|incorrect|missed|stale|corrected|does not exist|not found)"),("map confirmed",r"map(?:per)?[^.\n]{0,60}(?:confirmed|accurate|checked out|verified)")):
        if re.search(p,txt,re.I): notes[k]+=1
print("pre-flight remarks on maps (Codex window):",dict(notes))
