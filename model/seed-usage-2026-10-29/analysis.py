#!/usr/bin/env python3
"""Three-day analysis, 2026-10-22: every team transcript (sessions and subagents) since
2026-10-18 16:57 CDT, priced at published API rates (BenchLM, 2026-10-21), split by
role, model, effort and period. Writes runs.csv and analysis.json beside this script.
Prices per 1M tokens: in, 5m write, 1h write, cache read, out."""
import json, glob, os, re, collections, statistics, subprocess, csv
from datetime import datetime
P = os.path.expanduser("~/.claude/projects"); HERE = os.path.dirname(os.path.abspath(__file__))
PRICE = {"opus": (4, 5, 8, .20, 20), "sonnet": (2, 2.5, 4, .10, 10),
         "haiku": (.10, .125, .20, .01, .50), "haiku_big": (.50, .625, 1.0, .05, 2.50),
         "sol": (2, 2, 2, .10, 10), "astra": (10, 10, 10, 1, 50), "luna": (.10, .10, .10, .01, .50)}
VENDOR = {"opus": "claude", "sonnet": "claude", "haiku": "claude", "sol": "codex", "astra": "codex", "luna": "codex"}
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
NOW = datetime.now().timestamp()
PERIODS = [("A first cut", T("2026-10-18T16:57"), T("2026-10-19T23:42")),
           ("B trimmed+Sol coder", T("2026-10-19T23:42"), T("2026-10-20T17:15")),
           ("C lean, Astra lead", T("2026-10-20T17:15"), T("2026-10-21T12:15")),
           ("D lean, Opus lead", T("2026-10-21T12:15"), T("2026-10-21T17:21")),
           ("H hang+recovery", T("2026-10-21T17:21"), T("2026-10-21T21:10")),
           ("E standard (overnight)", T("2026-10-21T21:10"), NOW)]
START = PERIODS[0][1]
def period(t): return next((n for n, a, b in PERIODS if a <= t < b), None)
def fam(m):
    m = (m or "").lower()
    for k in ("opus", "sonnet", "haiku", "sol", "astra", "luna"):
        if k in m: return k
    return None
def role_of(at):
    for rx, r in ((r"^bilby-coordinate", "request-lead"), (r"^smythe-map", "port-mapper"),
                  (r"^(smythe5|kong5|newton5|perkins5|kinsta5|simms5|adams5)", "specialist"),
                  (r"^smythe", "preflight"), (r"^tester", "test-writer"), (r"^adams-comments", "comment-reviewer"),
                  (r"^adams", "change-reviewer"), (r"^bilby-haiku", "coder:haiku"), (r"^bilby-(sol|opus|sonnet)", "coder:port"),
                  (r"^bilby-zone", "zone-coordinator"), (r"^bilby-mid", "aimodel-worker")):
        if re.match(rx, at or ""): return r
    return "other-sub"
def effort_of(at):
    m = re.search(r"-(low|medium|high|xhigh|max)$", at or ""); return m[1] if m else "?"
STAFFROLE = {"orc": "orchestrator", "Kong": "integration-builder", "Nagatha": "spec-guard", "Perkins": "security-reviewer"}
def main_role(name, lanes):
    if name in STAFFROLE: return STAFFROLE[name]
    if name.startswith("Designer"): return "designer"
    if name in lanes: return "zone-coordinator"
    return "staff-other"
def launch_effort(team, name):
    f = f"/Users/bob/devlop/team-{team}/team/launch/{name}.sh"
    if os.path.exists(f):
        m = re.search(r"'--effort' '(\w+)'", open(f).read()); return m[1] if m else "default"
    return "?"
runs = []; seen = set(); proxyish = collections.Counter()
def scan(f, team, kind, role, agent, eff, name):
    r = dict(team=team, kind=kind, role=role, agent=agent, effort=eff, name=name, file=os.path.basename(f),
             t0=None, t1=None, calls=0, usd=0.0, usd_claude=0.0, usd_codex=0.0, tok=0, out=0, models=collections.Counter(),
             commits=0, spawns=0, spawn_types=collections.Counter(), texts=[], delivered=False, by_period=collections.Counter())
    for line in open(f, errors="ignore"):
        if '"timestamp"' not in line: continue
        try: d = json.loads(line)
        except ValueError: continue
        ts = d.get("timestamp")
        if not ts: continue
        t = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        if t < START: continue
        r["t0"] = r["t0"] or t; r["t1"] = t
        if d.get("type") == "user" and "Report delivered" in line: r["delivered"] = True
        if d.get("type") != "assistant": continue
        m = d.get("message") or {}
        for c in m.get("content") or []:
            if not isinstance(c, dict): continue
            if c.get("type") == "text" and c.get("text", "").strip(): r["texts"].append(c["text"])
            if c.get("type") == "tool_use":
                inp = c.get("input") or {}
                if c.get("name") == "Bash" and re.search(r"git commit", str(inp.get("command", ""))): r["commits"] += 1
                if c.get("name") in ("Agent", "Task"): r["spawns"] += 1; r["spawn_types"][inp.get("subagent_type", "?")] += 1
        u = m.get("usage"); mid = m.get("id")
        if not u or mid in seen: continue
        seen.add(mid); fm = fam(m.get("model"))
        if not fm: continue
        cc = u.get("cache_creation") or {}
        w1 = cc.get("ephemeral_1h_input_tokens", 0) or 0
        w5 = cc.get("ephemeral_5m_input_tokens", 0) if cc else (u.get("cache_creation_input_tokens", 0) or 0)
        w5 = w5 or 0
        rd = u.get("cache_read_input_tokens", 0) or 0; inp = u.get("input_tokens", 0) or 0; out = u.get("output_tokens", 0) or 0
        prompt = inp + w5 + w1 + rd
        pk = "haiku_big" if fm == "haiku" and prompt > 100_000 else fm
        pi, p5, p1, pr, po = PRICE[pk]
        usd = (inp * pi + w5 * p5 + w1 * p1 + rd * pr + out * po) / 1e6
        r["calls"] += 1; r["usd"] += usd; r["usd_" + VENDOR[fm]] += usd; r["tok"] += prompt + out; r["out"] += out
        r["models"][fm] += 1; r["by_period"][period(t)] += usd
        proxyish[fm + "_tok"] += prompt + out; proxyish[fm + "_usd"] += usd
    if r["t0"]: runs.append(r)
for team in ("moot", "aimodel", "bench", "forge"):
    sf = f"/Users/bob/devlop/team-{team}/team/sessions.json"
    if not os.path.exists(sf): continue
    lanes = set(json.load(open(f"/Users/bob/devlop/team-{team}/team/team.json")).get("lanes", {})) if os.path.exists(f"/Users/bob/devlop/team-{team}/team/team.json") else set()
    for name, v in json.load(open(sf)).items():
        mr = main_role(name, lanes); eff = launch_effort(team, name)
        for sid in [v["id"], *v.get("previous", [])]:
            for f in glob.glob(f"{P}/*/{sid}.jsonl"):
                if os.path.getmtime(f) >= START: scan(f, team, "main", mr, name, eff, name)
            for f in glob.glob(f"{P}/*/{sid}/subagents/**/*.jsonl", recursive=True):
                if os.path.getmtime(f) < START: continue
                mt = f[:-6] + ".meta.json"
                at = json.load(open(mt)).get("agentType", "?") if os.path.exists(mt) else "?"
                scan(f, team, "sub", role_of(at), at, effort_of(at), name)
# ---- outcomes
def verdict(r):
    tail = " ".join(r["texts"][-2:])[-1500:]
    return next((v for v in ("RESCOPE", "RED", "AMBER", "GREEN", "FAIL", "PASS") if re.search(rf"\b{v}\b", tail)), "")
for r in runs:
    r["verdict"] = verdict(r)
    last = r["texts"][-1][-400:] if r["texts"] else ""
    r["asks"] = bool(re.search(r"\?\s*$|\b(need|want) (your|a) (decision|call|answer)|which do you|should I\b", last, re.I))
    r["finished"] = r["delivered"] or bool(last.strip())
    r["minutes"] = (r["t1"] - r["t0"]) / 60
    r["period"] = period(r["t0"])
    r["model"] = r["models"].most_common(1)[0][0] if r["models"] else "?"
# ---- accepted requests (Request: trailers on lane SWT branches), per period
acc = collections.Counter(); accset = {}
repo = "/Users/bob/devlop/team-moot/exchange/mootx01-ee-integration-exchange"
log = subprocess.run(["git", "-C", repo, "log", "--all", "--since=2026-10-18 16:00", "--format=%ct%x09%(trailers:key=Request,valueonly,separator=%x2C)"],
                     capture_output=True, text=True).stdout
for line in log.splitlines():
    ct, _, req = line.partition("\t")
    for q in [x.strip() for x in req.split(",") if x.strip()]:
        t = int(ct)
        if q not in accset or t < accset[q]: accset[q] = t
for q, t in accset.items():
    p = period(t)
    if p: acc[p] += 1
ex = subprocess.run(["git", "-C", repo, "log", "exchange", "--since=2026-10-18 16:00", "--first-parent", "--format=%ct"], capture_output=True, text=True).stdout.split()
exc = collections.Counter(period(int(x)) for x in ex)
# ---- write
with open(os.path.join(HERE, "runs.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["team", "kind", "role", "agent", "model", "effort", "period", "start", "minutes", "calls", "usd", "usd_claude", "usd_codex", "tok", "out", "commits", "spawns", "verdict", "finished", "asks", "lane"])
    for r in runs:
        w.writerow([r["team"], r["kind"], r["role"], r["agent"], r["model"], r["effort"], r["period"], datetime.fromtimestamp(r["t0"]).strftime("%m-%d %H:%M"),
                    f"{r['minutes']:.1f}", r["calls"], f"{r['usd']:.4f}", f"{r['usd_claude']:.4f}", f"{r['usd_codex']:.4f}", r["tok"], r["out"], r["commits"], r["spawns"], r["verdict"], r["finished"], r["asks"], r["name"]])
# period summary (all teams and moot)
PS = {}
for n, a, b in PERIODS:
    h = (min(b, NOW) - a) / 3600
    rs = [r for r in runs if r["team"] == "moot"]
    usd = sum(r["by_period"][n] for r in rs)
    cl = sum(r["by_period"][n] for r in rs if True)  # by vendor below
    leads = [r for r in rs if r["role"] == "request-lead" and r["period"] == n]
    PS[n] = dict(hours=round(h, 1), moot_usd=round(usd, 2), moot_usd_per_h=round(usd / h, 2) if h else 0,
                 all_usd=round(sum(r["by_period"][n] for r in runs), 2),
                 accepted=acc[n], exchange_pushups=exc[n], accepted_per_h=round(acc[n] / h, 2) if h else 0,
                 usd_per_accepted=round(usd / acc[n], 2) if acc[n] else None,
                 lead_runs=len(leads), lead_commit_rate=round(sum(1 for r in leads if r["commits"]) / len(leads), 2) if leads else None,
                 lead_median_min=round(statistics.median([r["minutes"] for r in leads]), 1) if leads else None)
# vendor split per period (moot)
for n, a, b in PERIODS:
    v = collections.Counter()
    for r in runs:
        if r["team"] != "moot": continue
        # approximate split by run vendor share
        tot = r["usd"] or 1
        v["claude"] += r["by_period"][n] * r["usd_claude"] / tot; v["codex"] += r["by_period"][n] * r["usd_codex"] / tot
    PS[n]["moot_claude_usd"] = round(v["claude"], 2); PS[n]["moot_codex_usd"] = round(v["codex"], 2)
# role x model x effort (moot)
G = collections.defaultdict(list)
for r in runs:
    if r["team"] == "moot": G[(r["role"], r["model"], r["effort"])].append(r)
RT = []
for (role, model, eff), rs in sorted(G.items(), key=lambda kv: -sum(x["usd"] for x in kv[1])):
    n = len(rs)
    RT.append(dict(role=role, model=model, effort=eff, runs=n, usd=round(sum(x["usd"] for x in rs), 2),
                   usd_med=round(statistics.median([x["usd"] for x in rs]), 3), min_med=round(statistics.median([x["minutes"] for x in rs]), 1),
                   min_p90=round(sorted(x["minutes"] for x in rs)[int(0.9 * (n - 1))], 1),
                   calls_med=statistics.median([x["calls"] for x in rs]),
                   finished=round(sum(x["finished"] for x in rs) / n, 2), committed=round(sum(1 for x in rs if x["commits"]) / n, 2),
                   asks=round(sum(x["asks"] for x in rs) / n, 2), spawns_med=statistics.median([x["spawns"] for x in rs]),
                   verdicts=dict(collections.Counter(x["verdict"] for x in rs if x["verdict"])),
                   periods=dict(collections.Counter(x["period"] for x in rs))))
json.dump(dict(periods=PS, roles=RT, transcript_totals={k: round(v, 2) for k, v in proxyish.items()}), open(os.path.join(HERE, "analysis.json"), "w"), indent=1)
print("done", len(runs), "runs")
