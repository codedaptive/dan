"""Bash calls by moot subagents since START (env, default v2 start): by model, how many took >10 min, and the slow ones
whose command is trivial (graft/rg/git/ls/cat/head/printf/pwd/test) -> likely harness stalls, not work.
Run: python3 -I stallcheck.py -> stallcheck.out"""
import glob, json, os, datetime, collections, re
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.expanduser("~/.claude/projects")
T0 = datetime.datetime.fromisoformat(os.environ.get("START", "2026-10-27T20:34")).timestamp()
TRIV = re.compile(r'^"?(graft|rg|git|ls|cat|head|tail|printf|pwd|test|wc|sed -n|find)\b')
def ts(s): return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
st = collections.defaultdict(lambda: [0, 0, 0]); out = []
for f in glob.glob(f"{P}/-Users-bob-devlop-team-moot-*/*/subagents/agent-*.jsonl"):
    if os.path.getmtime(f) < T0: continue
    pend = {}; model = None
    for l in open(f, errors="ignore"):
        try: d = json.loads(l)
        except ValueError: continue
        t = d.get("timestamp")
        if not t: continue
        t = ts(t)
        if t < T0: continue
        m = d.get("message") or {}
        if d.get("type") == "assistant":
            model = m.get("model") or model
            for b in m.get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Bash": pend[b["id"]] = (t, json.dumps(b["input"].get("command", ""))[:80])
        elif d.get("type") == "user" and isinstance(m.get("content"), list):
            for b in m["content"]:
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in pend:
                    t0, cmd = pend.pop(b["tool_use_id"])
                    fam = "sol" if "sol" in (model or "") else (model or "?").replace("claude-", "").split("-")[0]
                    s = st[fam]; s[0] += 1
                    if t - t0 > 600:
                        s[1] += 1; triv = bool(TRIV.match(cmd)); s[2] += triv
                        out.append(f"  {datetime.datetime.fromtimestamp(t0):%m-%d %H:%M} {round((t-t0)/60):4d} min {fam:6s} {'TRIVIAL' if triv else 'work   '} {cmd}")
o = [f"Bash calls by moot subagents since {datetime.datetime.fromtimestamp(T0):%m-%d %H:%M}: model: done | >10 min | of those, trivial commands (likely stalls)"]
o += [f"  {k:8s} {v[0]:6d} | {v[1]:4d} | {v[2]:4d}" for k, v in sorted(st.items())]
o += ["Slow calls:"] + sorted(out)
open(os.path.join(HERE, "stallcheck.out"), "w").write("\n".join(o))
