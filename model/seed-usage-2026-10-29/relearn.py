"""Relearn cost: from each start (launch, resume, compaction, subagent spawn) to the
first productive action (Agent, Edit, Write, MultiEdit, codeteam say, git commit,
zone-tool ledger), per role. Cost weights: Opus 5, Sonnet 3, Haiku 1 per M input;
5m write 1.25, 1h write 2, read 0.1, output 5."""
import json, glob, os, re, collections, statistics
from datetime import datetime
P=os.path.expanduser("~/.claude/projects"); since=datetime(2026,10,16,5,0).astimezone().timestamp()
STAFF={"Nagatha","Kong","Perkins","Designer-Moot"}; price={"opus":5,"sonnet":3,"haiku":1}
def fam(at): return re.sub(r"-(opus|haiku|sonnet)-5-5-[a-z]+$","",at) if at else "?"
def productive(x):
    n=x.get("name"); i=x.get("input",{})
    if n in ("Agent","Edit","Write","MultiEdit"): return True
    c=i.get("command","") if n=="Bash" else ""
    return bool(re.search(r"codeteam say|git commit|zone-tool ledger", c))
def kind(x):
    n=x.get("name")
    if n=="Bash":
        c=x["input"].get("command","")
        if "watch" in c: return "watch"
        if "graft" in c: return "graft"
        if re.search(r"\bgit\b",c): return "git"
        if re.search(r"\b(rg|grep|find|ls)\b",c): return "search"
        if re.search(r"\b(cat|sed|head|tail)\b",c): return "read"
        if "zone-tool" in c: return "zone-tool"
        if re.search(r"\b(make|swift|cargo)\b",c): return "build"
        return "bash-other"
    if n.startswith("mcp__") and "moot" in n: return "moot"
    return n
S=collections.defaultdict(list); MIX=collections.defaultdict(collections.Counter); TOT=collections.Counter(); ORI=collections.Counter()
def run(f, role, segment_starts):
    seen=set(); seg=None
    for line in open(f,errors="ignore"):
        d=json.loads(line); ts=d.get("timestamp")
        if not ts or datetime.fromisoformat(ts.replace("Z","+00:00")).timestamp()<since: continue
        m=d.get("message") or {}; c=m.get("content")
        if segment_starts(d):
            if seg and not seg["done"]: S[role].append(seg)
            seg={"calls":0,"cost":0.0,"done":False,"ctx0":None}
        if d.get("type")!="assistant" or not isinstance(m,dict): continue
        u=m.get("usage"); mdl=m.get("model") or ""
        if u and m.get("id") not in seen:
            seen.add(m.get("id")); p=next((price[k] for k in price if k in mdl),5); cc=u.get("cache_creation") or {}
            w5=cc.get("ephemeral_5m_input_tokens",0) if cc else u.get("cache_creation_input_tokens",0); w1=cc.get("ephemeral_1h_input_tokens",0)
            cost=p*(u.get("input_tokens",0)+1.25*w5+2*w1+0.1*u.get("cache_read_input_tokens",0)+5*u.get("output_tokens",0))/1e6
            TOT[role]+=cost
            if seg and not seg["done"]:
                seg["calls"]+=1; seg["cost"]+=cost; ORI[role]+=cost
                if seg["ctx0"] is None: seg["ctx0"]=u.get("input_tokens",0)+u.get("cache_creation_input_tokens",0)+u.get("cache_read_input_tokens",0)
        if seg and not seg["done"] and isinstance(c,list):
            for x in c:
                if isinstance(x,dict) and x.get("type")=="tool_use":
                    if productive(x): seg["done"]=True; S[role].append(seg); break
                    MIX[role][kind(x)]+=1
for team in ("moot",):
    for name,v in json.load(open(f"/Users/bob/devlop/team-{team}/team/sessions.json")).items():
        main="orc" if name=="orc" else (name if name in STAFF else "zone-coordinator")
        for sid in [v["id"],*v.get("previous",[])]:
            for f in glob.glob(f"{P}/*/{sid}.jsonl"):
                if os.path.getmtime(f)<since: continue
                first=[True]
                def starts(d, first=first):
                    if first[0] and d.get("type") in ("user","assistant"): first[0]=False; return True
                    c=(d.get("message") or {}).get("content")
                    return d.get("type")=="user" and isinstance(c,str) and c.startswith("This session is being continued")
                run(f, main, starts)
            for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl",recursive=True):
                if os.path.getmtime(f)<since: continue
                mt=f[:-6]+".meta.json"; role=fam(json.load(open(mt)).get("agentType","?")) if os.path.exists(mt) else "?"
                first=[True]
                def starts(d, first=first):
                    if first[0]: first[0]=False; return True
                    return False
                run(f, role, starts)
grand=sum(TOT.values())
print(f"{'role':20}{'starts':>7}{'med calls':>10}{'p90 calls':>10}{'med $':>8}{'med ctx0 k':>11}{'orient $':>9}{'% role':>7}{'% all':>7}")
for r in sorted(S, key=lambda r:-ORI[r])[:12]:
    xs=S[r]; calls=sorted(s["calls"] for s in xs); costs=sorted(s["cost"] for s in xs); c0=sorted((s["ctx0"] or 0) for s in xs)
    p90=calls[int(0.9*(len(calls)-1))]
    print(f"{r[:20]:20}{len(xs):7}{statistics.median(calls):10.0f}{p90:10}{statistics.median(costs):8.2f}{statistics.median(c0)/1e3:11.0f}{ORI[r]:9.0f}{100*ORI[r]/max(1,TOT[r]):7.0f}{100*ORI[r]/grand:7.1f}")
print(f"\norientation total ${sum(ORI.values()):.0f} of ${grand:.0f} = {100*sum(ORI.values())/grand:.0f}%")
for r in ("zone-coordinator","bilby-coordinate","bilby","orc","Kong"):
    print(r, "orientation tool mix:", MIX[r].most_common(8))
