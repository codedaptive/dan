"""Coordinator Agent calls in team-moot since 10-28 22:00 UTC: how long each held the session before returning
(the deaf window), and whether it came back async. Run: python3 -I coordag.py"""
import glob,json,os,collections,datetime as D
P=os.path.expanduser("~/.claude/projects"); rows=[]
for f in glob.glob(P+"/-Users-bob-devlop-team-moot-*workcrews*/*.jsonl"):
    st={}
    for l in open(f,errors="ignore"):
        try:d=json.loads(l)
        except: continue
        ts=d.get("timestamp","")
        if ts<"2026-10-28T22:00": continue
        cont=(d.get("message") or {}).get("content")
        if not isinstance(cont,list): continue
        for b in cont:
            if b.get("type")=="tool_use" and b["name"]=="Agent": st[b["id"]]=(ts,b["input"].get("run_in_background","unset"),b["input"].get("subagent_type",""))
            if b.get("type")=="tool_result" and b.get("tool_use_id") in st:
                t0,bg,at=st.pop(b["tool_use_id"]); t=json.dumps(b.get("content"))
                dt=(D.datetime.fromisoformat(ts.replace("Z","+00:00"))-D.datetime.fromisoformat(t0.replace("Z","+00:00"))).total_seconds()
                rows.append((dt,"async" if "Async agent launched" in t or "background" in t[:300].lower() else "fg",bg,at,f.split("workcrews-")[1].split("-")[0],t0[:16]))
rows.sort(reverse=True)
for r in rows[:12]: print(f"{r[0]/60:6.0f} min {r[1]:5s} bg={r[2]} {r[3]} {r[4]} {r[5]}Z")
print("async >60s:",sum(1 for r in rows if r[1]=="async" and r[0]>60), "of", sum(1 for r in rows if r[1]=="async"))
