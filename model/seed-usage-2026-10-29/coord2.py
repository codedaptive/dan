import json,glob,os,re
P=os.path.expanduser("~/.claude/projects"); S=json.load(open("/Users/bob/devlop/team-moot/team/sessions.json"))
for lane,pat in [("AriaMcpKit",r"ResidentDaemon|interface_tools"),("SynapseKit",r"MigrationTests"),("aria-mcp-server",r"AriaMCPMain")]:
    v=S[lane]
    for sid in [v["id"],*v.get("previous",[])]:
        for f in glob.glob(f"{P}/*/{sid}.jsonl"):
            last=""
            for line in open(f,errors="ignore"):
                try:d=json.loads(line)
                except:continue
                m=d.get("message") or {}
                if d.get("type")!="assistant" or not isinstance(m,dict):continue
                for x in m.get("content") or []:
                    if x.get("type")=="text": last=x["text"]
                    if x.get("type")=="tool_use" and x["name"] in("Edit","Write","MultiEdit") and re.search(pat,x["input"].get("file_path","")):
                        i=x["input"]; ns=i.get("new_string") or i.get("content") or ""; os_=i.get("old_string","")
                        print(f"== {lane} {d['timestamp'][:16]} {i['file_path'].split('/')[-1]}  -{os_.count(chr(10))+1 if os_ else 0}/+{ns.count(chr(10))+1} lines\n  why: {last[:300]!r}\n  new: {ns[:200]!r}")
