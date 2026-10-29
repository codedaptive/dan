#!/usr/bin/env python3
"""Token efficiency before and after zones v2, team-moot (sessions and subagents).

Usage: efficiency.py [after_start_local] [after_end_local]
  defaults: after = 2026-10-18T16:57 to now; before = 2026-10-16T05:00 to the halt 2026-10-17T09:03.

Cost units approximate API dollars: Opus 5, Sonnet 3, Haiku 1 per M input;
5m write 1.25x, 1h write 2x, cache read 0.1x, output 5x. Same weights as compare.py and relearn.py.
Efficiency = cost per unit of work (commit, 1k lines written), not cost per hour.
Orientation = cost from each start (launch, resume, compaction, subagent spawn) to the first
productive action (Agent, Edit, Write, MultiEdit, codeteam say, git commit/merge, zone-tool ledger)."""
import json, glob, os, re, sys, collections, statistics
from datetime import datetime
P = os.environ.get("CLAUDE_PROJECTS", os.path.expanduser("~/.claude/projects"))
TEAM = os.environ.get("TEAM_DIR", "/Users/bob/devlop/team-moot/team")
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
a_start = T(sys.argv[1]) if len(sys.argv) > 1 else T("2026-10-18T16:57")
a_end = T(sys.argv[2]) if len(sys.argv) > 2 else datetime.now().timestamp()
W = {"before": (T("2026-10-16T05:00"), T("2026-10-17T09:03")), "after": (a_start, a_end)}
H = {w: (b - a) / 3600 for w, (a, b) in W.items()}
STAFF = {"Nagatha", "Kong", "Perkins", "Designer-Moot"}
PRICE = {"opus": 5, "sonnet": 3, "haiku": 1}
def fam(at): return re.sub(r"-(opus|haiku|sonnet)-5-5-[a-z]+$", "", at) if at else "?"
def win(t): return next((k for k, (a, b) in W.items() if a <= t < b), None)
def ts_of(d):
    ts = d.get("timestamp")
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() if ts else None
def productive(x):
    n = x.get("name"); i = x.get("input", {}) or {}
    if n in ("Agent", "Task", "Edit", "Write", "MultiEdit"): return True
    c = i.get("command", "") if n == "Bash" else ""
    return bool(re.search(r"codeteam say|git (commit|merge)|zone-tool ledger", c))
def lines_of(x):
    n = x.get("name"); i = x.get("input", {}) or {}
    if n in ("Edit", "MultiEdit"): return sum(str(e.get("new_string", "")).count("\n") + 1 for e in (i.get("edits") or [i]))
    if n == "Write": return str(i.get("content", "")).count("\n") + 1
    return 0

S = {w: collections.Counter() for w in W}                     # totals per window
R = {w: collections.defaultdict(collections.Counter) for w in W}  # per role
M = {w: collections.Counter() for w in W}                     # cost per model family
SEG = {w: collections.defaultdict(list) for w in W}           # orientation segments per role
seen = set()

def run(f, role, is_main):
    seg = None; first = True
    for line in open(f, errors="ignore"):
        try: d = json.loads(line)
        except Exception: continue
        t = ts_of(d)
        if t is None: continue
        w = win(t)
        m = d.get("message") or {}
        if not isinstance(m, dict): m = {}
        c = m.get("content")
        start = False
        if first and d.get("type") in ("user", "assistant"): start = True; first = False
        elif is_main and d.get("type") == "user" and isinstance(c, str) and c.startswith("This session is being continued"): start = True
        if start:
            seg = {"w": w, "calls": 0, "cost": 0.0, "ctx0": None, "done": False} if w else None
            if seg: SEG[w][role].append(seg)
        if not w or d.get("type") != "assistant": continue
        u = m.get("usage"); mdl = m.get("model") or ""
        if u and m.get("id") not in seen:
            seen.add(m.get("id"))
            fm = next((k for k in PRICE if k in mdl), "other"); p = PRICE.get(fm, 5)
            cc = u.get("cache_creation") or {}
            w5 = cc.get("ephemeral_5m_input_tokens", 0) if cc else u.get("cache_creation_input_tokens", 0)
            w1 = cc.get("ephemeral_1h_input_tokens", 0) if cc else 0
            inp, rd, out = u.get("input_tokens", 0), u.get("cache_read_input_tokens", 0), u.get("output_tokens", 0)
            cw = u.get("cache_creation_input_tokens", 0)
            cost = p * (inp + 1.25 * w5 + 2 * w1 + 0.1 * rd + 5 * out) / 1e6
            ctx = inp + rd + cw
            for X in (S[w], R[w][role]):
                X["cost"] += cost; X["calls"] += 1; X["ctx"] += ctx; X["out"] += out
                X["in_fresh"] += inp; X["in_read"] += rd; X["in_write"] += cw
            M[w][fm if fm != "other" else (mdl or "?")] += cost
            if seg and seg["w"] == w and not seg["done"]:
                seg["calls"] += 1; seg["cost"] += cost
                if seg["ctx0"] is None: seg["ctx0"] = ctx
        if isinstance(c, list):
            for x in c:
                if not isinstance(x, dict) or x.get("type") != "tool_use": continue
                n = x.get("name"); i = x.get("input", {}) or {}
                ln = lines_of(x); S[w]["lines"] += ln; R[w][role]["lines"] += ln
                if n == "Bash":
                    cmd = i.get("command", "")
                    if "codeteam watch" in cmd: S[w]["watch"] += 1; R[w][role]["watch"] += 1
                    if re.search(r"git (commit|merge)", cmd): S[w]["commits"] += 1
                if n in ("Agent", "Task"): S[w]["spawns"] += 1
                if seg and seg["w"] == w and not seg["done"] and productive(x): seg["done"] = True

sessions = json.load(open(f"{TEAM}/sessions.json"))
for name, v in sessions.items():
    main = "orc" if name == "orc" else (name if name in STAFF else "zone-coordinator")
    for sid in [v["id"], *v.get("previous", [])]:
        for f in glob.glob(f"{P}/*/{sid}.jsonl"):
            if os.path.getmtime(f) >= W["before"][0]: run(f, main, True)
        for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl", recursive=True):
            if os.path.getmtime(f) < W["before"][0]: continue
            mt = f[:-6] + ".meta.json"
            role = fam(json.load(open(mt)).get("agentType", "?")) if os.path.exists(mt) else "?"
            run(f, role, False)

def pct(a, b): return f"{100*(b-a)/a:+6.0f}%" if a else "      "
def line(lbl, a, b, f="{:>11.1f}"): print(f"{lbl:30}" + f.format(a) + f.format(b) + "  " + pct(a, b))
B, A = S["before"], S["after"]
print(f"team-moot   before {H['before']:.1f} h   after {H['after']:.1f} h "
      f"({datetime.fromtimestamp(W['after'][0]):%m-%d %H:%M} to {datetime.fromtimestamp(W['after'][1]):%m-%d %H:%M})\n")
print(f"{'EFFICIENCY (lower is better)':30}{'before':>11}{'after':>11}  change")
line("cost per commit/merge", B["cost"]/max(B["commits"],1), A["cost"]/max(A["commits"],1), "{:>11.2f}")
line("cost per 1k lines written", 1000*B["cost"]/max(B["lines"],1), 1000*A["cost"]/max(A["lines"],1), "{:>11.2f}")
line("calls per commit/merge", B["calls"]/max(B["commits"],1), A["calls"]/max(A["commits"],1), "{:>11.0f}")
line("avg context per call (k)", B["ctx"]/max(B["calls"],1)/1e3, A["ctx"]/max(A["calls"],1)/1e3, "{:>11.0f}")
line("cache read share of input %", 100*B["in_read"]/max(B["ctx"],1), 100*A["in_read"]/max(A["ctx"],1), "{:>11.1f}")
ob = sum(s["cost"] for r in SEG["before"].values() for s in r); oa = sum(s["cost"] for r in SEG["after"].values() for s in r)
line("orientation share of spend %", 100*ob/max(B["cost"],1e-9), 100*oa/max(A["cost"],1e-9))
print(f"\n{'THROUGHPUT (per hour)':30}{'before':>11}{'after':>11}  change")
for k, l, f in [("cost","cost units","{:>11.1f}"),("calls","model calls","{:>11.0f}"),("commits","commits+merges","{:>11.1f}"),
                ("lines","lines written","{:>11.0f}"),("spawns","agents spawned","{:>11.1f}"),("watch","watch calls","{:>11.0f}")]:
    line(l, B[k]/H["before"], A[k]/H["after"], f)
print("\nMODEL SHARE OF COST")
for w in W:
    t = sum(M[w].values()) or 1
    print(f"  {w:7}", ", ".join(f"{k} {100*v/t:.0f}%" for k, v in M[w].most_common() if v/t >= 0.005))
print(f"\nORIENTATION PER START {'':8}{'starts b':>9}{'starts a':>9}{'med calls b':>12}{'med calls a':>12}{'med $ b':>9}{'med $ a':>9}{'ctx0 b':>8}{'ctx0 a':>8}")
roles = sorted(set(SEG["before"]) | set(SEG["after"]), key=lambda r: -sum(s["cost"] for s in SEG["after"].get(r, [])))
def med(xs, k, scale=1):
    v = [(s[k] or 0) for s in xs]
    return statistics.median(v) / scale if v else None
def fm_(v, f): return f.format(v) if v is not None else " " * (len(f.format(0)) - 1) + "-"
for r in roles[:12]:
    b, a = SEG["before"].get(r, []), SEG["after"].get(r, [])
    print(f"{r[:30]:30}{len(b):>9}{len(a):>9}{fm_(med(b,'calls'),'{:>12.0f}')}{fm_(med(a,'calls'),'{:>12.0f}')}"
          f"{fm_(med(b,'cost'),'{:>9.2f}')}{fm_(med(a,'cost'),'{:>9.2f}')}{fm_(med(b,'ctx0',1e3),'{:>7.0f}k')}{fm_(med(a,'ctx0',1e3),'{:>7.0f}k')}")
print(f"\n{'ROLE':30}{'%cost b':>8}{'%cost a':>8}{'$/h b':>8}{'$/h a':>8}{'ctx b':>8}{'ctx a':>8}{'lines/$ b':>10}{'lines/$ a':>10}")
for r in sorted(set(R["before"]) | set(R["after"]), key=lambda r: -R["after"][r]["cost"])[:14]:
    b, a = R["before"][r], R["after"][r]
    cx = lambda v: f"{v['ctx']/v['calls']/1e3:7.0f}k" if v["calls"] else "       -"
    lp = lambda v: f"{v['lines']/v['cost']:10.0f}" if v["cost"] else "         -"
    print(f"{r[:30]:30}{100*b['cost']/max(B['cost'],1e-9):8.1f}{100*a['cost']/max(A['cost'],1e-9):8.1f}"
          f"{b['cost']/H['before']:8.1f}{a['cost']/H['after']:8.1f}{cx(b)}{cx(a)}{lp(b)}{lp(a)}")
