"""Why coders stop: handbacks of port-coder / mechanical-coder / test-writer runs in team-moot since START that the
outcome parser calls 'blocked'. Prints seat, lane, model, start, and the handback's first 500 chars (the reason).
Run: python3 -I blocked.py -> blocked.out"""
import glob, json, os, datetime, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from calibrate import seat_of, outcome
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.expanduser("~/.claude/projects")
T0 = datetime.datetime.fromisoformat(os.environ.get("START", "2026-10-27T20:34")).timestamp()
o = []
for f in glob.glob(f"{P}/-Users-bob-devlop-team-moot-*/*/subagents/agent-*.jsonl"):
    if os.path.getmtime(f) < T0: continue
    try: at = json.load(open(f[:-6] + ".meta.json")).get("agentType", "")
    except Exception: continue
    seat = seat_of(at)
    if seat not in ("port-coder", "mechanical-coder", "test-writer"): continue
    hb = None; model = None; first = None
    for l in open(f, errors="ignore"):
        try: d = json.loads(l)
        except ValueError: continue
        first = first or d.get("timestamp")
        m = d.get("message") or {}
        if d.get("type") == "assistant":
            model = m.get("model") or model
            for b in m.get("content") or []:
                if isinstance(b, dict) and b.get("name") == "SubagentHandback": hb = json.dumps(b.get("input"))
    if not first or datetime.datetime.fromisoformat(first.replace("Z", "+00:00")).timestamp() < T0: continue
    if hb and outcome(seat, hb) == "blocked":
        lane = f.split("workcrews-")[1].split("-")[0] if "workcrews-" in f else "?"
        txt = json.loads(hb).get("message", hb) if hb.startswith("{") else hb
        o.append(f"=== {seat} {at} {lane} {model} {first[11:16]}Z\n{str(txt)[:500]}\n")
open(os.path.join(HERE, "blocked.out"), "w").write("\n".join(o) + f"\n{len(o)} blocked handbacks\n")
