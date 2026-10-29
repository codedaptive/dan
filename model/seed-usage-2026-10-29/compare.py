import json,glob,os,re,collections,sys
from datetime import datetime
P=os.path.expanduser("~/.claude/projects")
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
W={"before":(T("2026-10-16T05:00"),T("2026-10-17T09:03")),"after":(T("2026-10-18T16:57"),datetime.now().timestamp())}
STAFF={"Nagatha","Kong","Perkins","Designer-Moot"}
price={"opus":5,"sonnet":3,"haiku":1}
def fam(at): return re.sub(r"-(opus|haiku|sonnet)-5-5-[a-z]+$","",at) if at else "?"
R={w:collections.defaultdict(collections.Counter) for w in W}
M={w:collections.Counter() for w in W}; S={w:collections.Counter() for w in W}; seen=set()
lanes=json.load(open("/Users/bob/devlop/team-moot/team/team.json"))["lanes"]
for name,v in json.load(open("/Users/bob/devlop/team-moot/team/sessions.json")).items():
    main="orc" if name=="orc" else (name if name in STAFF else "zone-coordinator")
    for sid in [v["id"],*v.get("previous",[])]:
        fl=[(f,main,True) for f in glob.glob(f"{P}/*/{sid}.jsonl")]
        for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl",recursive=True):
            mt=f[:-6]+".meta.json"; at=json.load(open(mt)).get("agentType","?") if os.path.exists(mt) else "?"
            fl.append((f,fam(at),False))
        for f,role,ismain in fl:
            if not os.path.exists(f) or os.path.getmtime(f)<W["before"][0]: continue
            for line in open(f,errors="ignore"):
                try: d=json.loads(line)
                except: continue
                ts=d.get("timestamp")
                if not ts: continue
                t=datetime.fromisoformat(ts.replace("Z","+00:00")).timestamp()
                w=next((k for k,(a,b) in W.items() if a<=t<b),None)
                if not w: continue
                m=d.get("message") or {}
                if d.get("type")!="assistant" or not isinstance(m,dict): continue
                u=m.get("usage"); mdl=(m.get("model") or "")
                if u and m.get("id") not in seen:
                    seen.add(m.get("id")); fm=next((k for k in price if k in mdl),"other"); p=price.get(fm,5)
                    cc=u.get("cache_creation") or {}
                    w5=cc.get("ephemeral_5m_input_tokens",0) if cc else u.get("cache_creation_input_tokens",0)
                    c=p*(u.get("input_tokens",0)+1.25*w5+2*cc.get("ephemeral_1h_input_tokens",0)+0.1*u.get("cache_read_input_tokens",0)+5*u.get("output_tokens",0))/1e6
                    ctx=u.get("input_tokens",0)+u.get("cache_read_input_tokens",0)+u.get("cache_creation_input_tokens",0)
                    R[w][role]["cost"]+=c; R[w][role]["calls"]+=1; R[w][role]["ctx"]+=ctx
                    M[w][fm if fm!="other" else mdl]+=c
                    S[w]["cost"]+=c; S[w]["calls"]+=1; S[w]["out"]+=u.get("output_tokens",0)
                for x in m.get("content") or []:
                    if not isinstance(x,dict) or x.get("type")!="tool_use": continue
                    n=x["name"]; i=x.get("input",{})
                    if n in("Edit","MultiEdit"):
                        for e in (i.get("edits") or [i]): S[w]["lines"]+=str(e.get("new_string","")).count("\n")+1; R[w][role]["lines"]+=str(e.get("new_string","")).count("\n")+1
                    elif n=="Write": S[w]["lines"]+=str(i.get("content","")).count("\n")+1; R[w][role]["lines"]+=str(i.get("content","")).count("\n")+1
                    elif n=="Bash":
                        cmd=i.get("command","")
                        if "codeteam watch" in cmd: S[w]["watch"]+=1; R[w][role]["watch"]+=1
                        if re.search(r"git (commit|merge)",cmd): S[w]["commits"]+=1
                    elif n=="Agent": S[w]["spawns"]+=1
H={w:(b-a)/3600 for w,(a,b) in W.items()}
print(f"hours: before {H['before']:.1f}  after {H['after']:.1f}\n")
print(f"{'per hour':22}{'before':>10}{'after':>10}{'change':>9}")
def row(lbl,a,b,fmt="{:10.1f}"):
    ch=f"{100*(b-a)/a:+8.0f}%" if a else ""
    print(f"{lbl:22}"+fmt.format(a)+fmt.format(b)+ch)
for k,l in [("cost","cost units"),("calls","model calls"),("out","output tok"),("lines","lines written"),("commits","commits+merges"),("spawns","agents spawned"),("watch","watch calls")]:
    row(l,S['before'][k]/H['before'],S['after'][k]/H['after'],"{:10.0f}" if k not in("cost",) else "{:10.1f}")
for w in W:
    pl=S[w]["cost"]/max(S[w]["lines"],1)*1000; pc=S[w]["cost"]/max(S[w]["commits"],1)
    print(f"{w:7} cost per 1k lines {pl:7.2f}   cost per commit {pc:6.2f}")
print("\nmodel share of cost")
for w in W:
    t=sum(M[w].values()); print(f"  {w:7}", ", ".join(f"{k} {100*v/t:.0f}%" for k,v in M[w].most_common()))
print(f"\n{'role':20}{'%cost b':>8}{'%cost a':>8}{'u/h b':>8}{'u/h a':>8}{'ctx b':>8}{'ctx a':>8}{'watch/h b':>10}{'watch/h a':>10}")
roles=sorted(set(R['before'])|set(R['after']),key=lambda r:-(R['after'][r]['cost']/H['after']))
for r in roles[:16]:
    b,a=R['before'][r],R['after'][r]
    ctx=lambda v:f"{v['ctx']/max(v['calls'],1)/1000:7.0f}k" if v['calls'] else "      -"
    print(f"{r[:20]:20}{100*b['cost']/S['before']['cost']:8.1f}{100*a['cost']/S['after']['cost']:8.1f}{b['cost']/H['before']:8.1f}{a['cost']/H['after']:8.1f}{ctx(b):>8}{ctx(a):>8}{b['watch']/H['before']:10.0f}{a['watch']/H['after']:10.0f}")
