#!/usr/bin/env python3
"""Effect of the 2026-10-19 cuts (fixed prompt trimmed at 23:47 CDT; Sol first coder from ~23:15).
before = 2026-10-19 11:15 -> 23:47 (leadership already xhigh); after = 23:47 -> now. team-moot.
Cost units: Opus 5, Sonnet 3, Haiku 1 per M input; 5m write 1.25x, 1h write 2x, read 0.1x, output 5x.
Codex (gpt-*) calls are counted in tokens only: they draw on the Codex quota, not Claude's."""
import json, glob, os, re, collections, statistics
from datetime import datetime
P = os.path.expanduser("~/.claude/projects"); TEAM = "/Users/bob/devlop/team-moot/team"
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
import sys
A0, CUT = T(sys.argv[1]), T(sys.argv[2]); now = datetime.now().timestamp()
W = {"before": (A0, CUT), "after": (CUT, now)}
H = {w: (b - a) / 3600 for w, (a, b) in W.items()}
PRICE = {"opus": 5, "sonnet": 3, "haiku": 1}
STAFF = {"orc", "Designer-Moot", "Kong", "Nagatha", "Perkins"}
def fam(at): return re.sub(r"-(opus|haiku|sonnet|sol)-[0-9]-[0-9]-[a-z]+$", "", at) if at else "?"
def win(t): return next((k for k, (a, b) in W.items() if a <= t < b), None)
def ts(d):
    s = d.get("timestamp"); return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None
C = {w: collections.defaultdict(collections.Counter) for w in W}     # per role
FIRST = {w: collections.defaultdict(list) for w in W}                # first-request prompt per subagent
COMMITS = {w: 0 for w in W}
CX = {w: collections.Counter() for w in W}; CXC = {w: collections.Counter() for w in W}
seen = set()
def model_class(m):
    m = (m or "").lower()
    if m.startswith("gpt") or "sol" in m or "codex" in m: return "codex"
    return next((k for k in PRICE if k in m), "?")
def run(f, role):
    first = True
    for line in open(f, errors="ignore"):
        if '"assistant"' not in line: continue
        try: d = json.loads(line)
        except ValueError: continue
        if d.get("type") != "assistant": continue
        m = d.get("message") or {}; u = m.get("usage"); t = ts(d)
        if not u or not t: continue
        for x in m.get("content") or []:
            if isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") == "Bash" and re.search(r"git commit", str((x.get("input") or {}).get("command", ""))):
                w0 = win(t)
                if w0: COMMITS[w0] += 1
        if m.get("id") in seen: continue
        seen.add(m.get("id")); w = win(t)
        cc = u.get("cache_creation") or {}
        w5 = cc.get("ephemeral_5m_input_tokens", u.get("cache_creation_input_tokens", 0) if not cc else 0); w1 = cc.get("ephemeral_1h_input_tokens", 0)
        rd = u.get("cache_read_input_tokens", 0); inp = u.get("input_tokens", 0); out = u.get("output_tokens", 0)
        prompt = inp + rd + (u.get("cache_creation_input_tokens", 0) or 0)
        if first and w and role[0] == "sub": FIRST[w][role[1]].append(prompt)
        first = False
        if not w: continue
        mc = model_class(m.get("model")); r = C[w][role[1]]
        r["calls"] += 1; r[mc + "_calls"] += 1; r["prompt"] += prompt; r["out"] += out; r["w5"] += w5; r["w1"] += w1; r["rd"] += rd
        if mc in PRICE:
            p = PRICE[mc]; r["cost"] += p * (inp + 1.25 * w5 + 2 * w1 + 0.1 * rd + 5 * out) / 1e6
            r["cost_" + mc] += p * (inp + 1.25 * w5 + 2 * w1 + 0.1 * rd + 5 * out) / 1e6
        else:
            r["codex_tok"] += prompt + out
            CX[w][re.sub(r"\(.*", "", m.get("model") or "?")] += prompt + out
            CXC[w][re.sub(r"\(.*", "", m.get("model") or "?")] += 1
for name, v in json.load(open(f"{TEAM}/sessions.json")).items():
    main = "staff:" + name if name in STAFF else "lane-coordinator"
    for sid in [v["id"], *v.get("previous", [])]:
        for f in glob.glob(f"{P}/*/{sid}.jsonl"):
            if os.path.getmtime(f) >= W["before"][0]: run(f, ("main", main))
        for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl", recursive=True):
            if os.path.getmtime(f) < W["before"][0]: continue
            mt = f[:-6] + ".meta.json"
            at = json.load(open(mt)).get("agentType", "?") if os.path.exists(mt) else "?"
            mm = re.match(r"bilby-(opus|sonnet|haiku|sol)-", at)
            run(f, ("sub", f"bilby({mm[1]})" if mm else fam(at)))
def k(x): return f"{x/1000:.1f}k"
print(f"windows: before {H['before']:.1f} h, after {H['after']:.1f} h\n")
print("Opening prompt per subagent spawn (median tokens, first request)")
print(f"{'role':24}{'before':>10}{'n':>5}{'after':>10}{'n':>5}{'change':>9}")
for role in sorted(set(FIRST['before']) | set(FIRST['after'])):
    b, a = FIRST["before"].get(role, []), FIRST["after"].get(role, [])
    if len(b) + len(a) < 3: continue
    mb = statistics.median(b) if b else 0; ma = statistics.median(a) if a else 0
    ch = f"{(ma-mb)/mb*100:+.0f}%" if mb and ma else ""
    print(f"{role:24}{k(mb):>10}{len(b):>5}{k(ma):>10}{len(a):>5}{ch:>9}")
print("\nClaude cost units per hour, by role")
print(f"{'role':24}{'before/h':>10}{'after/h':>10}{'change':>9}{'calls/h b':>11}{'calls/h a':>11}")
tot = {w: collections.Counter() for w in W}
for role in sorted(set(C['before']) | set(C['after']), key=lambda r: -C['before'][r]['cost']):
    b, a = C["before"][role], C["after"][role]
    for w, r in (("before", b), ("after", a)): tot[w].update(r)
    cb, ca = b["cost"] / H["before"], a["cost"] / H["after"]
    if cb + ca < 0.05: continue
    ch = f"{(ca-cb)/cb*100:+.0f}%" if cb else ""
    print(f"{role:24}{cb:>10.2f}{ca:>10.2f}{ch:>9}{b['calls']/H['before']:>11.0f}{a['calls']/H['after']:>11.0f}   opus/h {b['cost_opus']/H['before']:5.2f} -> {a['cost_opus']/H['after']:5.2f}")
print()
for w in W:
    r = tot[w]; h = H[w]
    pr = r["prompt"] / max(r["calls"], 1)
    print(f"{w:7} cost/h {r['cost']/h:6.2f}  opus/h {r['cost_opus']/h:6.2f}  sonnet/h {r['cost_sonnet']/h:5.2f}  haiku/h {r['cost_haiku']/h:5.2f}"
          f"  calls/h {r['calls']/h:5.0f}  avg prompt {k(pr)}  writes/h {k((r['w5']+r['w1'])/h)}  out/h {k(r['out']/h)}"
          f"  commits {COMMITS[w]} ({COMMITS[w]/h:.1f}/h)  cost/commit {r['cost']/max(COMMITS[w],1):.2f}  codex calls {r['codex_calls']}  codex tok {r['codex_tok']/1e6:.1f}M")

print("\nCodex by model (tokens M per hour, calls per hour)")
for mdl in sorted(set(CX["before"]) | set(CX["after"])):
    print(f"  {mdl:16} {CX['before'][mdl]/1e6/H['before']:6.2f} M/h {CXC['before'][mdl]/H['before']:6.0f} c/h  ->  {CX['after'][mdl]/1e6/H['after']:6.2f} M/h {CXC['after'][mdl]/H['after']:6.0f} c/h")
