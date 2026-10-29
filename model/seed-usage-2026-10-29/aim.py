"""team-aimodel: last 24 h by session and role, with model. Same cost weights as cut.py."""
import json, glob, os, re, collections, statistics
from datetime import datetime
P = os.path.expanduser("~/.claude/projects"); TEAM = "/Users/bob/devlop/team-aimodel/team"
now = datetime.now().timestamp(); since = now - 24 * 3600
PRICE = {"opus": 5, "sonnet": 3, "haiku": 1}
C = collections.defaultdict(collections.Counter); FIRST = collections.defaultdict(list); MODELS = collections.defaultdict(collections.Counter)
seen = set()
def cls(m):
    m = (m or "").lower()
    return next((k for k in PRICE if k in m), "codex" if m.startswith("gpt") else m or "?")
def run(f, role, sub):
    first = True
    for line in open(f, errors="ignore"):
        if '"assistant"' not in line: continue
        try: d = json.loads(line)
        except ValueError: continue
        m = d.get("message") or {}; u = m.get("usage"); ts = d.get("timestamp")
        if d.get("type") != "assistant" or not u or not ts or m.get("id") in seen: continue
        t = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        seen.add(m.get("id"))
        cc = u.get("cache_creation") or {}
        w5 = cc.get("ephemeral_5m_input_tokens", 0); w1 = cc.get("ephemeral_1h_input_tokens", 0)
        if not cc: w5 = u.get("cache_creation_input_tokens", 0)
        rd = u.get("cache_read_input_tokens", 0); inp = u.get("input_tokens", 0); out = u.get("output_tokens", 0)
        if first and sub and t >= since: FIRST[role].append(inp + rd + (u.get("cache_creation_input_tokens", 0) or 0))
        first = False
        if t < since: continue
        mc = cls(m.get("model")); MODELS[role][m.get("model")] += 1
        r = C[role]; r["calls"] += 1; r["w"] += w5 + w1; r["rd"] += rd; r["out"] += out
        if mc in PRICE:
            k = PRICE[mc] / 1e6
            r["cost"] += k * (inp + 1.25 * w5 + 2 * w1 + 0.1 * rd + 5 * out)
            r["c_write"] += k * (1.25 * w5 + 2 * w1); r["c_read"] += k * 0.1 * rd; r["c_out"] += k * 5 * out
            if w5 + w1 > 50000: r["rewrites"] += 1
        if w1: r["w1"] += w1
for name, v in json.load(open(f"{TEAM}/sessions.json")).items():
    for sid in [v["id"], *v.get("previous", [])]:
        for f in glob.glob(f"{P}/*/{sid}.jsonl"):
            if os.path.getmtime(f) >= since: run(f, "main:" + name, False)
        for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl", recursive=True):
            if os.path.getmtime(f) < since: continue
            mt = f[:-6] + ".meta.json"
            at = json.load(open(mt)).get("agentType", "?") if os.path.exists(mt) else "?"
            run(f, f"{name}>{at}", True)
tot = sum(r["cost"] for r in C.values())
print(f"team-aimodel, last 24 h: {tot:.1f} cost units ({tot/24:.2f}/h)\n")
print(f"{'session or subagent':40}{'cost':>8}{'share':>7}{'calls':>7}{'1h-write share':>15}  models")
for role, r in sorted(C.items(), key=lambda x: -x[1]["cost"]):
    if r["cost"] < 0.2: continue
    ms = ", ".join(f"{k}:{v}" for k, v in MODELS[role].most_common(3))
    print(f"{role:40}{r['cost']:>8.1f}{r['cost']/tot*100:>6.0f}%{r['calls']:>7}{(r['w1']/max(r['w'],1))*100:>14.0f}%  {ms}")
print("\nmain sessions: where the cost goes")
for role, r in sorted(C.items(), key=lambda x: -x[1]["cost"]):
    if role.startswith("main:") and r["cost"] > 1:
        print(f"  {role:16} write {r['c_write']/r['cost']*100:3.0f}%  read {r['c_read']/r['cost']*100:3.0f}%  output {r['c_out']/r['cost']*100:3.0f}%  rewrites>50k {r['rewrites']}")
print("\nopening prompt per subagent spawn (median):")
for role, v in sorted(FIRST.items(), key=lambda x: -len(x[1]))[:10]:
    print(f"  {role:40} {statistics.median(v)/1000:6.1f}k  n={len(v)}")
