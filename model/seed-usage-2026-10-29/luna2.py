import json,glob,os,re
from datetime import datetime
os.chdir(os.path.expanduser("~/.claude/projects"))
C=datetime.fromisoformat("2026-10-20T17:15").astimezone().timestamp()
def at(f):
    m=f[:-6]+".meta.json"
    return json.load(open(m)).get("agentType","") if os.path.exists(m) else ""
fs=[f for f in glob.glob("*team-moot*/*/subagents/**/*.jsonl",recursive=True) if os.path.getmtime(f)>C]
luna=sorted([f for f in fs if "luna" in at(f)],key=os.path.getmtime)
for f in luna[-2:]:
    rows=[json.loads(l) for l in open(f,errors="ignore") if l.strip()]
    for d in reversed(rows):
        if d.get("type")=="assistant":
            c=(d.get("message") or {}).get("content")
            txt=c if isinstance(c,str) else " ".join(x.get("text","") for x in c if isinstance(x,dict) and x.get("type")=="text")
            if txt.strip(): print("LUNA final:",txt[:600].replace("\n"," ")); break
hits=[]
for f in [f for f in fs if at(f).startswith("smythe-sol")]:
    t=open(f,errors="ignore").read()
    for m in re.finditer(r"[^.\"]{0,160}\bmap(?:per|s)?\b[^.\"]{0,40}(?:wrong|incorrect|missed|stale|corrected|does not exist|omitted|missing)[^.\"]{0,160}",t,re.I):
        hits.append(m.group(0).replace("\\n"," ")[:280])
print(len(hits),"pre-flight remarks; samples:")
for h in hits[:6]: print(" -",h)
