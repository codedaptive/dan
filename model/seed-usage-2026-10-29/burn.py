#!/usr/bin/env python3
"""Token burn per 10-minute window across the three teams (sessions and their
subagents). Writes burn.csv beside this script and prints the last windows.
Cost units weight tokens by relative price: input 1, cache write 2 (1h),
cache read 0.1, output 5."""
import json, glob, os, sys, collections
from datetime import datetime, timezone, timedelta
P = os.path.expanduser("~/.claude/projects")
HERE = os.path.dirname(os.path.abspath(__file__))
STAFF = {"Designer-Moot", "Nagatha", "Kong", "Perkins"}
def group(name, sub):
    if sub: return "subagents"
    return "orc" if name == "orc" else ("staff" if name in STAFF else "lanes")
B = collections.defaultdict(lambda: collections.Counter())
M = collections.defaultdict(lambda: collections.Counter())
since = datetime.now(timezone.utc) - timedelta(hours=float(sys.argv[1]) if len(sys.argv) > 1 else 8)
for team in ("moot", "bench", "aimodel"):
    for name, v in json.load(open(f"/Users/bob/devlop/team-{team}/team/sessions.json")).items():
        files = []
        for sid in [v["id"], *v.get("previous", [])]:
            files += [(f, False) for f in glob.glob(f"{P}/*/{sid}.jsonl")]
            files += [(f, True) for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl", recursive=True)]
        seen = set()
        for f, sub in files:
            if datetime.fromtimestamp(os.path.getmtime(f), timezone.utc) < since: continue
            for line in open(f, errors="ignore"):
                if '"usage"' not in line: continue
                try: d = json.loads(line)
                except Exception: continue
                m = d.get("message") or {}
                u = m.get("usage") if isinstance(m, dict) else None
                if not u or d.get("type") != "assistant" or m.get("id") in seen: continue
                seen.add(m.get("id"))
                ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
                if ts < since: continue
                w = ts.replace(minute=ts.minute - ts.minute % 10, second=0, microsecond=0)
                c = (u.get("input_tokens", 0) + 2 * u.get("cache_creation_input_tokens", 0)
                     + 0.1 * u.get("cache_read_input_tokens", 0) + 5 * u.get("output_tokens", 0))
                g = group(name, sub)
                B[w][g] += c; B[w][g + "_calls"] += 1; B[w]["total"] += c; B[w]["calls"] += 1
                mdl = (m.get("model") or "?").replace("claude-", "")
                M[w][mdl] += c
rows = sorted(B.items())
with open(os.path.join(HERE, "burn.csv"), "w") as out:
    out.write("window_local,total_M,calls,orc_M,orc_calls,staff_M,staff_calls,lanes_M,lanes_calls,subagents_M,subagents_calls\n")
    for w, c in rows:
        lt = w.astimezone().strftime("%H:%M")
        out.write(f"{lt},{c['total']/1e6:.2f},{c['calls']},{c['orc']/1e6:.2f},{c['orc_calls']},{c['staff']/1e6:.2f},"
                  f"{c['staff_calls']},{c['lanes']/1e6:.2f},{c['lanes_calls']},{c['subagents']/1e6:.2f},{c['subagents_calls']}\n")
print(open(os.path.join(HERE, "burn.csv")).read())

# Cost per model per window, for the model ladder.
with open(os.path.join(HERE, "burn-models.csv"), "w") as out:
    names = sorted({k for v in M.values() for k in v if k != "<synthetic>"})
    out.write("window," + ",".join(names) + "\n")
    for w in sorted(M):
        out.write(w.astimezone().strftime("%H:%M") + "," + ",".join(f"{M[w][n]/1e6:.2f}" for n in names) + "\n")
