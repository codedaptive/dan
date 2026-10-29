import json, glob, os, collections, re
from datetime import datetime
P=os.path.expanduser("~/.claude/projects"); since=datetime(2026,10,16,5,0).astimezone().timestamp()
STAFF={"Nagatha","Kong","Perkins","Designer-Moot"}
price={"opus":5,"sonnet":3,"haiku":1}
A=collections.defaultdict(collections.Counter); seen=set()
def fam(at): return re.sub(r"-(opus|haiku|sonnet)-5-5-[a-z]+$","",at) if at else "?"
for team in ("moot",):
    lanes=json.load(open(f"/Users/bob/devlop/team-{team}/team/team.json"))["lanes"]
    for name,v in json.load(open(f"/Users/bob/devlop/team-{team}/team/sessions.json")).items():
        main = "orc" if name=="orc" else (name if name in STAFF else "zone-coordinator")
        for sid in [v["id"],*v.get("previous",[])]:
            fl=[(f,main) for f in glob.glob(f"{P}/*/{sid}.jsonl")]
            for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl",recursive=True):
                mt=f[:-6]+".meta.json"; at=json.load(open(mt)).get("agentType","?") if os.path.exists(mt) else "?"
                fl.append((f,fam(at)))
            for f,role in fl:
                if not os.path.exists(f) or os.path.getmtime(f)<since: continue
                for line in open(f,errors="ignore"):
                    d=json.loads(line); ts=d.get("timestamp")
                    if not ts or datetime.fromisoformat(ts.replace("Z","+00:00")).timestamp()<since: continue
                    m=d.get("message") or {}
                    if d.get("type")!="assistant" or not isinstance(m,dict): continue
                    u=m.get("usage"); mdl=(m.get("model") or "")
                    if u and m.get("id") not in seen:
                        seen.add(m.get("id")); p=next((price[k] for k in price if k in mdl),5)
                        cc=u.get("cache_creation") or {}
                        A[role]["cost"]+=p*(u.get("input_tokens",0)+1.25*cc.get("ephemeral_5m_input_tokens",u.get("cache_creation_input_tokens",0) if not cc else 0)+2*cc.get("ephemeral_1h_input_tokens",0)+0.1*u.get("cache_read_input_tokens",0)+5*u.get("output_tokens",0))/1e6
                        A[role]["out_tok"]+=u.get("output_tokens",0)
                    for x in m.get("content") or []:
                        if not isinstance(x,dict): continue
                        if x.get("type")=="thinking": A[role]["think_chars"]+=len(x.get("thinking",""))
                        if x.get("type")=="tool_use":
                            n=x["name"]; i=x.get("input",{})
                            if n in ("Edit","MultiEdit"):
                                A[role]["edits"]+=1
                                for e in (i.get("edits") or [i]): A[role]["lines"]+=str(e.get("new_string","")).count("\n")+1
                            elif n=="Write": A[role]["writes"]+=1; A[role]["lines"]+=str(i.get("content","")).count("\n")+1
                            elif n=="Agent": A[role]["dispatch"]+=1
                            elif n=="Bash":
                                c=i.get("command","")
                                if re.search(r"codeteam say .* (REQUEST|ANSWER|NOTE) ",c) or "codeteam say" in c: A[role]["messages"]+=1
                                if re.search(r"git (commit|merge|push)",c): A[role]["commits/merges"]+=1
tot=sum(v["cost"] for v in A.values())
print(f"{'role':24}{'cost%':>6}{'out Mtok':>9}{'think MB':>9}{'edits':>7}{'writes':>7}{'lines':>8}{'dispatch':>9}{'msgs':>6}{'commit':>7}")
for r,v in sorted(A.items(), key=lambda kv:-kv[1]["cost"])[:20]:
    print(f"{r[:24]:24}{100*v['cost']/tot:6.1f}{v['out_tok']/1e6:9.2f}{v['think_chars']/1e6:9.2f}{v['edits']:7}{v['writes']:7}{v['lines']:8}{v['dispatch']:9}{v['messages']:6}{v['commits/merges']:7}")
