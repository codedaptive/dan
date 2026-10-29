import subprocess, collections, json, re
from datetime import datetime
repo="/Users/bob/devlop/team-moot/exchange/mootx01-ee-integration-exchange"
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
NOW=datetime.now().timestamp()
P=[("A",T("2026-10-18T16:57"),T("2026-10-19T23:42")),("B",T("2026-10-19T23:42"),T("2026-10-20T17:15")),("C",T("2026-10-20T17:15"),T("2026-10-21T12:15")),("D",T("2026-10-21T12:15"),T("2026-10-21T17:21")),("H",T("2026-10-21T17:21"),T("2026-10-21T21:10")),("E",T("2026-10-21T21:10"),NOW)]
out=subprocess.run(["git","-C",repo,"log","exchange","--first-parent","--since=2026-10-18 16:00","--shortstat","--format=@%ct|%an"],capture_output=True,text=True).stdout
S=collections.defaultdict(collections.Counter); cur=None
for line in out.splitlines():
    if line.startswith("@"):
        ct,an=line[1:].split("|",1); t=int(ct); p=next((n for n,a,b in P if a<=t<b),None)
        kind="lane" if an.startswith("Coord-") else ("designer" if an.startswith("Designer") else "other")
        cur=(p,kind); S[p][kind+"_commits"]+=1
    elif cur and "changed" in line:
        ins=re.search(r"(\d+) insertion",line); dels=re.search(r"(\d+) deletion",line)
        S[cur[0]][cur[1]+"_lines"]+=(int(ins[1]) if ins else 0)+(int(dels[1]) if dels else 0)
for n,a,b in P: print(n, round((min(b,NOW)-a)/3600,1), dict(S[n]))
json.dump({k:dict(v) for k,v in S.items()},open("/Users/bob/devlop/codeteam/scratchpad/usage/exchange.json","w"))
