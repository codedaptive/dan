"""Codex vs Claude quality by role, team-moot. Claude window: 10-19 23:47 to 10-20 17:15 CDT; Codex: 10-20 17:15 to now."""
import json, glob, os, re, collections, statistics as st, subprocess
from datetime import datetime
P = os.path.expanduser("~/.claude/projects")
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
W = {"claude": (T("2026-10-19T23:47"), T("2026-10-20T17:15")), "codex": (T("2026-10-20T17:15"), datetime.now().timestamp())}
H = {w: (b - a) / 3600 for w, (a, b) in W.items()}
def win(t): return next((k for k, (a, b) in W.items() if a <= t < b), None)
def role(at):
    if at.startswith("adams-comments"): return None
    for k, r in (("adams", "reviewer"), ("bilby-coordinate", "lead"), ("smythe-map", "mapper"), ("smythe", "preflight"), ("tester", "tester"), ("bilby-", "coder")):
        if at.startswith(k): return r
    return None
R = collections.defaultdict(lambda: collections.defaultdict(list))
for f in glob.glob(f"{P}/*team-moot*/*/subagents/**/*.jsonl", recursive=True):
    if os.path.getmtime(f) < W["claude"][0]: continue
    mt = f[:-6] + ".meta.json"; at = json.load(open(mt)).get("agentType", "") if os.path.exists(mt) else ""
    r = role(at)
    if not r: continue
    t0 = None; texts = []; spawns = []; commits = 0
    for l in open(f, errors="ignore"):
        try: d = json.loads(l)
        except ValueError: continue
        if t0 is None and d.get("timestamp"): t0 = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).timestamp()
        if d.get("type") != "assistant": continue
        for c in (d.get("message") or {}).get("content") or []:
            if not isinstance(c, dict): continue
            if c.get("type") == "text": texts.append(c["text"])
            if c.get("type") == "tool_use" and c.get("name") in ("Agent", "Task"): spawns.append((c.get("input") or {}).get("subagent_type", ""))
            if c.get("type") == "tool_use" and re.search(r"git commit", str((c.get("input") or {}).get("command", ""))): commits += 1
    w = win(t0 or 0)
    if not w: continue
    tail = " ".join(texts[-2:])[-1500:]
    verdict = next((v for v in ("RESCOPE", "RED", "AMBER", "GREEN", "FAIL", "PASS") if re.search(rf"\b{v}\b", tail)), "?")
    R[w][r].append(dict(at=at, verdict=verdict, coder_spawns=[s for s in spawns if s.startswith("bilby-") and "coordinate" not in s],
                        commits=commits, model=("codex" if re.search(r"-(sol|astra|luna)-", at) else "claude")))
def pct(a, b): return f"{a/b*100:.0f}%" if b else "-"
out = []
for w in W:
    rv = R[w]["reviewer"]; ld = R[w]["lead"]; pf = R[w]["preflight"]; cd = R[w]["coder"]; ts = R[w]["tester"]
    first = [x for x in rv if x["verdict"] == "PASS" and not x["coder_spawns"]]
    rework = [x for x in rv if x["coder_spawns"]]
    opus_esc = sum(1 for x in rv + ld for s in x["coder_spawns"] if "-opus-" in s)
    out.append(f"== {w} window ({H[w]:.1f} h)")
    out.append(f"  reviewer   runs {len(rv)} ({dict(collections.Counter(x['model'] for x in rv))})  PASS first time {len(first)} = {pct(len(first), len(rv))}  sent back to a coder {len(rework)}  verdicts {dict(collections.Counter(x['verdict'] for x in rv))}")
    out.append(f"  coder      runs {len(cd)} ({dict(collections.Counter(re.sub(r'bilby-|-[0-9].*','',x['at']) for x in cd))})  escalations to Opus {opus_esc}")
    out.append(f"  lead       runs {len(ld)} ({dict(collections.Counter(x['model'] for x in ld))})  committed {sum(1 for x in ld if x['commits'])} = {pct(sum(1 for x in ld if x['commits']), len(ld))}  ends {dict(collections.Counter(x['verdict'] for x in ld))}")
    out.append(f"  preflight  runs {len(pf)} ({dict(collections.Counter(x['model'] for x in pf))})  calls {dict(collections.Counter(x['verdict'] for x in pf))}")
    out.append(f"  tester     runs {len(ts)} ({dict(collections.Counter(x['model'] for x in ts))})  per lead {len(ts)/max(len(ld),1):.1f}")
# Kong findings: first appearance of each K-number in the channel logs
first = {}
for f in glob.glob("/Users/bob/devlop/team-moot/workcrews/*/ledger/channel.log") + ["/Users/bob/devlop/team-moot/team/general.log"]:
    for line in open(f, errors="ignore"):
        m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d) \| Kong \|", line)
        if not m: continue
        ts = datetime.strptime(m[1], "%Y-%m-%d %H:%M").timestamp()
        for k in re.findall(r"\bK-(\d{2,4})\b", line):
            sev = re.search(rf"K-{k}[^|]{{0,40}}sev(?:erity)?\s*(\d)", line)
            if k not in first or ts < first[k][0]: first[k] = (ts, sev[1] if sev else "?")
acc = {w: 0 for w in W}
for swt in glob.glob("/Users/bob/devlop/team-moot/workcrews/*/mootx01-ee-exchange-*"):
    o = subprocess.run(["git", "-C", swt, "log", "--since=3.days", "--format=%ct %(trailers:key=Request,valueonly,separator=;)"], capture_output=True, text=True).stdout
    for l in o.splitlines():
        p = l.split(" ", 1)
        if len(p) == 2 and p[1].strip():
            w = win(float(p[0]))
            if w: acc[w] += 1
for w in W:
    ks = [(k, s) for k, (ts, s) in first.items() if win(ts) == w]
    out.append(f"  Kong new findings {len(ks)} (sev {dict(collections.Counter(s for _, s in ks))}) per accepted request {len(ks)/max(acc[w],1):.2f}  accepted requests {acc[w]} ({acc[w]/H[w]:.2f}/h)")
print("\n".join(out))
