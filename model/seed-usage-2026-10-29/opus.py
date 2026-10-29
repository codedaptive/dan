#!/usr/bin/env python3
"""Leadership xhigh effect and where Opus spends. team-moot, main transcripts and subagents."""
import json, glob, os, re, collections
from datetime import datetime
P = os.path.expanduser("~/.claude/projects"); TEAM = "/Users/bob/devlop/team-moot/team"
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
now = datetime.now().timestamp()
W = {"medium": (T("2026-10-18T16:57"), T("2026-10-19T11:11")), "xhigh": (T("2026-10-19T11:15"), now)}
H = {k: (b - a) / 3600 for k, (a, b) in W.items()}
LEAD = {"orc", "Designer-Moot", "Kong", "Nagatha", "Perkins"}
PRICE = {"opus": 5, "sonnet": 3, "haiku": 1}
def fam(at): return re.sub(r"-(opus|haiku|sonnet)-5-5-[a-z]+$", "", at) if at else "?"
L = {w: collections.defaultdict(collections.Counter) for w in W}      # leadership per session
O = {w: collections.defaultdict(collections.Counter) for w in W}      # opus by role
TOOLS = {w: collections.defaultdict(collections.Counter) for w in W}  # opus role tool mix
seen = set()
def kind(x):
    n = x.get("name"); i = x.get("input", {}) or {}
    if n == "Bash":
        c = i.get("command", "")
        for k, p in [("watch", r"codeteam watch"), ("graft", r"\bgraft\b"), ("git", r"\bgit\b"), ("search", r"\b(rg|grep|find|ls)\b"),
                     ("read", r"\b(cat|sed|head|tail)\b"), ("build/test", r"\b(make|swift|cargo|zone-tool)\b"), ("say", r"codeteam say")]:
            if re.search(p, c): return k
        return "bash-other"
    if n and n.startswith("mcp__") and "moot" in n: return "moot"
    return n or "?"
def run(f, role, lead_name):
    for line in open(f, errors="ignore"):
        if '"assistant"' not in line: continue
        try: d = json.loads(line)
        except Exception: continue
        ts = d.get("timestamp")
        if not ts or d.get("type") != "assistant": continue
        t = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        w = next((k for k, (a, b) in W.items() if a <= t < b), None)
        if not w: continue
        m = d.get("message") or {}; u = m.get("usage"); mdl = m.get("model") or ""
        if not u or m.get("id") in seen: continue
        seen.add(m.get("id")); fm = next((k for k in PRICE if k in mdl), "other"); p = PRICE.get(fm, 5)
        cc = u.get("cache_creation") or {}
        w5 = cc.get("ephemeral_5m_input_tokens", 0) if cc else u.get("cache_creation_input_tokens", 0)
        inp, rd, out = u.get("input_tokens", 0), u.get("cache_read_input_tokens", 0), u.get("output_tokens", 0)
        cost = p * (inp + 1.25 * w5 + 2 * cc.get("ephemeral_1h_input_tokens", 0) + 0.1 * rd + 5 * out) / 1e6
        ctx = inp + rd + u.get("cache_creation_input_tokens", 0)
        if lead_name:
            X = L[w][lead_name]; X["cost"] += cost; X["calls"] += 1; X["out"] += out; X["ctx"] += ctx
        if fm == "opus":
            X = O[w][role]; X["cost"] += cost; X["calls"] += 1; X["out"] += out; X["ctx"] += ctx
            X["out_cost"] += p * 5 * out / 1e6; X["read_cost"] += p * (0.1 * rd + inp) / 1e6; X["write_cost"] += p * (1.25 * w5 + 2 * cc.get("ephemeral_1h_input_tokens", 0)) / 1e6
            for x in m.get("content") or []:
                if isinstance(x, dict) and x.get("type") == "tool_use": TOOLS[w][role][kind(x)] += 1
for name, v in json.load(open(f"{TEAM}/sessions.json")).items():
    role = "orc" if name == "orc" else (name if name in LEAD | {"Designer-Moot"} else "zone-coordinator")
    for sid in [v["id"], *v.get("previous", [])]:
        for f in glob.glob(f"{P}/*/{sid}.jsonl"):
            if os.path.getmtime(f) >= W["medium"][0]: run(f, role, name if name in LEAD else None)
        for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl", recursive=True):
            if os.path.getmtime(f) < W["medium"][0]: continue
            mt = f[:-6] + ".meta.json"; at = json.load(open(mt)).get("agentType", "?") if os.path.exists(mt) else "?"
            run(f, fam(at), None)
print(f"windows: medium {H['medium']:.1f} h, xhigh {H['xhigh']:.1f} h\n")
print("LEADERSHIP (main session only)")
print(f"{'session':15}{'$/h med':>9}{'$/h xh':>9}{'chg':>7}{'calls/h m':>11}{'calls/h x':>11}{'out/call m':>12}{'out/call x':>12}{'ctx m':>8}{'ctx x':>8}")
tm = tx = 0
for n in sorted(LEAD):
    a, b = L["medium"][n], L["xhigh"][n]
    ra, rb = a["cost"]/H["medium"], b["cost"]/H["xhigh"]; tm += ra; tx += rb
    oc = lambda v: v["out"]/v["calls"] if v["calls"] else 0
    cx = lambda v: v["ctx"]/v["calls"]/1e3 if v["calls"] else 0
    print(f"{n:15}{ra:9.2f}{rb:9.2f}{(100*(rb-ra)/ra if ra else 0):6.0f}%{a['calls']/H['medium']:11.0f}{b['calls']/H['xhigh']:11.0f}{oc(a):12.0f}{oc(b):12.0f}{cx(a):7.0f}k{cx(b):7.0f}k")
print(f"{'TOTAL':15}{tm:9.2f}{tx:9.2f}{100*(tx-tm)/tm:6.0f}%\n")
for w in W:
    tot = sum(v["cost"] for v in O[w].values())
    print(f"OPUS BY ROLE ({w}, {tot/H[w]:.1f} units/h)")
    print(f"{'role':22}{'%opus':>7}{'u/h':>7}{'read%':>7}{'write%':>7}{'out%':>6}{'ctx':>7}  top tools")
    for r, v in sorted(O[w].items(), key=lambda kv: -kv[1]["cost"])[:9]:
        c = v["cost"] or 1
        print(f"{r[:22]:22}{100*v['cost']/tot:7.1f}{v['cost']/H[w]:7.1f}{100*v['read_cost']/c:7.0f}{100*v['write_cost']/c:7.0f}{100*v['out_cost']/c:6.0f}{v['ctx']/v['calls']/1e3:6.0f}k  {', '.join(f'{k} {n}' for k, n in TOOLS[w][r].most_common(5))}")
    print()
