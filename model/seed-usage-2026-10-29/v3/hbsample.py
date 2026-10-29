"""Sample the latest handbacks for given seats (team-moot, CTX1), to design outcome parsers.
Run: python3 -I hbsample.py port-mapper test-runner -> hbsample.out"""
import glob, json, os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.expanduser("~/.claude/projects")
want = set(sys.argv[1:]); T0 = agg.T("2026-10-25T16:12")
o = []; got = {w: 0 for w in want}
fs = sorted(glob.glob(f"{P}/-Users-bob-devlop-team-moot-*/*/subagents/*.jsonl"), key=os.path.getmtime, reverse=True)
for f in fs:
    if os.path.getmtime(f) < T0: break
    mt = f[:-6] + ".meta.json"
    try: at = json.load(open(mt)).get("agentType")
    except Exception: continue
    s = seat_of(at)
    if s not in want or got[s] >= 6: continue
    last = None
    for l in open(f, errors="ignore"):
        if "SubagentHandback" in l and '"tool_use"' in l:
            d = json.loads(l)
            for b in (d.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("name") == "SubagentHandback": last = b.get("input")
    if last is None: continue
    got[s] += 1
    o.append(f"=== {s} {at} {os.path.basename(f)}\n{json.dumps(last, indent=1)[:2500]}")
    if all(v >= 6 for v in got.values()): break
open(os.path.join(HERE, "hbsample.out"), "w").write("\n".join(o))
