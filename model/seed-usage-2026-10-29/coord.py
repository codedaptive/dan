#!/usr/bin/env python3
"""What zone coordinators did since a time: per lane, from the main transcript (not subagents)."""
import json, glob, os, re, sys, collections
from datetime import datetime
P = os.path.expanduser("~/.claude/projects"); TEAM = "/Users/bob/devlop/team-moot/team"
since = datetime.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else "2026-10-18T16:57").astimezone().timestamp()
team = json.load(open(f"{TEAM}/team.json")); lanes = set(team["lanes"])
sess = json.load(open(f"{TEAM}/sessions.json"))
PRICE = {"opus": 5, "sonnet": 3, "haiku": 1}
rows = []; samples = collections.defaultdict(list)
for name, v in sess.items():
    if name not in lanes: continue
    c = collections.Counter(); models = collections.Counter(); seen = set(); spawns = collections.Counter(); says = collections.Counter()
    for sid in [v["id"], *v.get("previous", [])]:
        for f in glob.glob(f"{P}/*/{sid}.jsonl"):
            if os.path.getmtime(f) < since: continue
            for line in open(f, errors="ignore"):
                try: d = json.loads(line)
                except Exception: continue
                ts = d.get("timestamp")
                if not ts or datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp() < since: continue
                m = d.get("message") or {}
                if not isinstance(m, dict): continue
                if d.get("type") == "user" and isinstance(m.get("content"), str) and m["content"].startswith("This session is being continued"): c["compactions"] += 1
                if d.get("type") != "assistant": continue
                u = m.get("usage"); mdl = m.get("model") or ""
                if u and m.get("id") not in seen:
                    seen.add(m.get("id")); fm = next((k for k in PRICE if k in mdl), "other"); p = PRICE.get(fm, 5)
                    cc = u.get("cache_creation") or {}
                    w5 = cc.get("ephemeral_5m_input_tokens", 0) if cc else u.get("cache_creation_input_tokens", 0)
                    c["cost"] += p * (u.get("input_tokens", 0) + 1.25*w5 + 2*cc.get("ephemeral_1h_input_tokens", 0) + 0.1*u.get("cache_read_input_tokens", 0) + 5*u.get("output_tokens", 0)) / 1e6
                    c["calls"] += 1; models[fm] += 1
                for x in m.get("content") or []:
                    if not isinstance(x, dict): continue
                    if x.get("type") == "text" and len(x.get("text","")) > 40: samples[name].append((ts, x["text"][:400]))
                    if x.get("type") != "tool_use": continue
                    n = x["name"]; i = x.get("input", {}) or {}
                    if n in ("Agent", "Task"): spawns[i.get("subagent_type", "?")] += 1
                    elif n in ("Edit", "Write", "MultiEdit"):
                        p_ = i.get("file_path", "")
                        if "/ledger/orders/" in p_: c["orders_written"] += 1
                        elif "/ledger/" in p_: c["ledger_edits"] += 1
                        else: c["CODE_EDITS"] += 1; samples[name + ":code"].append((ts, p_))
                    elif n == "Bash":
                        cmd = i.get("command", "")
                        mm = re.search(r"codeteam say \S+ \S+ \S+ (\w+)", cmd)
                        if mm: says[mm.group(1)] += 1
                        if "ANSWER codeteam idle" in cmd or "ANSWER codeteam busy" in cmd: c["idle_answers"] += 1
                        if re.search(r"zone-tool ledger add", cmd): c["intake"] += 1
                        if re.search(r"zone-tool ledger close", cmd): c["closed"] += 1
                        if re.search(r"git (commit|merge|cherry-pick)", cmd): c["git_land"] += 1
                        if "make test" in cmd or "zone-test" in cmd: c["own_tests"] += 1
                        if "watch" in cmd: c["watch"] += 1
    if c["calls"]:
        rows.append((name, c, models, spawns, says))
rows.sort(key=lambda r: -r[1]["cost"])
print(f"since {datetime.fromtimestamp(since):%m-%d %H:%M}\n")
print(f"{'lane':24}{'cost':>7}{'calls':>6}{'model':>8}{'intake':>7}{'orders':>7}{'leads':>6}{'review':>7}{'closed':>7}{'land':>5}{'idleA':>6}{'code!':>6}{'cmpct':>6}  says")
for name, c, models, spawns, says in rows:
    leads = sum(v for k, v in spawns.items() if "coordinate" in k); rev = sum(v for k, v in spawns.items() if "adams" in k)
    print(f"{name[:24]:24}{c['cost']:7.1f}{c['calls']:6}{models.most_common(1)[0][0]:>8}{c['intake']:7}{c['orders_written']:7}{leads:6}{rev:7}{c['closed']:7}{c['git_land']:5}{c['idle_answers']:6}{c['CODE_EDITS']:6}{c['compactions']:6}  {dict(says)}")
tot = collections.Counter()
for _, c, *_ in rows: tot.update(c)
print("\ntotals", {k: round(v, 1) for k, v in tot.items()})
print("\nother spawns:", collections.Counter(k for _, _, _, s, _ in rows for k in s.elements() if "coordinate" not in k and "adams" not in k).most_common(10))
json.dump({k: v[-40:] for k, v in samples.items()}, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "coord-samples.json"), "w"), indent=0)
