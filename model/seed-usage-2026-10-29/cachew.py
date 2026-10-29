import json, glob, os, re, collections
from datetime import datetime
P=os.path.expanduser("~/.claude/projects"); TEAM="/Users/bob/devlop/team-moot/team"
since=datetime.fromisoformat("2026-10-18T16:57").astimezone().timestamp()
def fam(at): return re.sub(r"-(opus|haiku|sonnet)-5-5-[a-z]+$","",at) if at else "?"
R=collections.defaultdict(collections.Counter)
for name,v in json.load(open(f"{TEAM}/sessions.json")).items():
    for sid in [v["id"],*v.get("previous",[])]:
        for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl",recursive=True):
            if os.path.getmtime(f)<since: continue
            mt=f[:-6]+".meta.json"; role=fam(json.load(open(mt)).get("agentType","?")) if os.path.exists(mt) else "?"
            if role not in ("bilby-coordinate","smythe","adams"): continue
            first=True; seen=set(); prev_t=None
            for line in open(f,errors="ignore"):
                if '"usage"' not in line: continue
                try: d=json.loads(line)
                except: continue
                m=d.get("message") or {}; u=m.get("usage")
                if not u or d.get("type")!="assistant" or m.get("id") in seen: continue
                seen.add(m.get("id")); cc=u.get("cache_creation") or {}
                w5=cc.get("ephemeral_5m_input_tokens",0); w1=cc.get("ephemeral_1h_input_tokens",0)
                t=datetime.fromisoformat(d["timestamp"].replace("Z","+00:00")).timestamp()
                X=R[role]
                if first: X["spawns"]+=1; X["first_w"]+=w5+w1; first=False
                else:
                    X["later_w5"]+=w5; X["later_w1"]+=w1; X["calls"]+=1
                    if prev_t and t-prev_t>300 and (w5+w1)>20000: X["big_rewrites_after_gap"]+=1; X["gap_rewrite_tok"]+=w5+w1
                    elif (w5+w1)>20000: X["big_rewrites_no_gap"]+=1
                X["w5"]+=w5; X["w1"]+=w1; X["read"]+=u.get("cache_read_input_tokens",0)
                prev_t=t
for r,X in R.items():
    print(f"{r:17} spawns {X['spawns']:4}  first-call write/spawn {X['first_w']/max(X['spawns'],1)/1e3:5.0f}k  "
          f"writes 5m {X['w5']/1e6:6.1f}M 1h {X['w1']/1e6:6.1f}M  later writes {(X['later_w5']+X['later_w1'])/1e6:6.1f}M  "
          f"big rewrites after >5min gap {X['big_rewrites_after_gap']} ({X['gap_rewrite_tok']/1e6:.1f}M)  big rewrites no gap {X['big_rewrites_no_gap']}  reads {X['read']/1e6:.0f}M")
