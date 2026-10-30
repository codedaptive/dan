#!/usr/bin/env python3
"""agg.py: aggregates calls.pkl (from spend.py) by team, role, model, effort, activity,
trigger, carry category, task and period. Writes spend.json and runs.pkl beside itself. Read-only on team files.

Pricing: a call is priced from its transcript model name (MODEL_PRICE_KEY, via norm_model and price_key, all in
prices.py), falling back to the substring family (prices.fam, recorded by spend.py). Input, output and cache-hit rates
for all 13 candidate models come from the "Per model" table of
/Users/bob/devlop/team-codeteam/design/Designer-Model/ledger/reports/how-to-call-models-2026-10-29.md; Sol's tier
above 272k comes from teams/moot.toml:26-28; the cache-write slots are as described in prices.py. A call whose
model has no price key (an unknown model) is counted in spend.json["unpriced"]. This is what
/Users/bob/devlop/team-codeteam/design/Designer-Model/docs/SPEC-role-tuning.md section "Calling the models"
(lines 99-112) requires: cost comes from transcript usage priced with that table; Claude Code's own costUSD is not
used."""
import json, glob, os, re, sys, collections, pickle, statistics
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.expanduser("~/.claude/projects")
sys.path.insert(0, HERE)  # prices.py sits beside this file; -I and spec_from_file_location leave HERE off sys.path
from prices import PRICE, MODEL_PRICE_KEY, HAIKU_BIG, norm_model, price_key, price
def T(s): return datetime.fromisoformat(s).astimezone().timestamp()
NOW = datetime.now().timestamp()
PERIODS = [("A first cut", T("2026-10-18T16:57"), T("2026-10-19T23:42")),
           ("B trimmed+Sol coder", T("2026-10-19T23:42"), T("2026-10-20T17:15")),
           ("C lean, Astra lead", T("2026-10-20T17:15"), T("2026-10-21T12:15")),
           ("D lean, Opus lead", T("2026-10-21T12:15"), T("2026-10-21T17:21")),
           ("H hang+recovery", T("2026-10-21T17:21"), T("2026-10-21T21:10")),
           ("E standard", T("2026-10-21T21:10"), T(os.environ.get("E_END", "2026-10-22T20:00"))),
           ("G halt+rebuild", T(os.environ.get("E_END", "2026-10-22T20:00")), T("2026-10-24T00:18")),
           ("F migration+relaunch", T("2026-10-24T00:18"), T("2026-10-25T02:30")),
           ("P plus off, idle", T("2026-10-25T02:30"), T("2026-10-25T03:34")),
           ("V v3 roster", T("2026-10-25T03:34"), T("2026-10-25T07:04")),
           ("W v3b opus lead", T("2026-10-25T07:04"), NOW + 1)]
def period(t): return next((n for n, a, b in PERIODS if a <= t < b), "?")
PROXY_START = T("2026-10-19T15:09")

# ---------- session map
SID = {}
TEAMS = {}
for sf in glob.glob("/Users/bob/devlop/team-*/team/sessions.json"):
    team = sf.split("/team-")[1].split("/")[0]
    try: d = json.load(open(sf))
    except Exception: continue
    tj = os.path.join(os.path.dirname(sf), "team.json")
    lanes = set(json.load(open(tj)).get("lanes", {})) if os.path.exists(tj) else set()
    TEAMS[team] = lanes
    for name, v in d.items():
        for sid in [v.get("id"), *v.get("previous", [])]:
            if sid: SID[sid] = (team, name)

def name_from_path(proj):
    """v2 (herdr) sessions are not in team/sessions.json; their working folder names them (2026-10-27)."""
    m = re.search(r"-devlop-team-[a-z]+-workcrews-(.+?)-(?:mootx01|requests|ledger|forge|fulcrum)", proj)
    if m: return m[1]
    for pat, n in (("-orchestrator-", "orc"), ("-designer-", "Designer-Moot"), ("-spec-review-", "Kong"),
                   ("-security-review-", "Perkins"), ("-integration-", "Nagatha"), ("-exchange-mootx01-ee-integration-exchange", "Nagatha"),
                   ("-design-mootx01", "orc")):
        if pat in proj: return n
    return None

def main_role(team, name):
    if name == "orc": return "orchestrator"
    if name == "Kong": return "spec-guard (Kong)"
    if name == "Nagatha": return "integration-builder (Nagatha)"
    if name == "Perkins": return "security-reviewer (Perkins)"
    if name.startswith("Designer"): return "designer"
    if name == "Backporter": return "backporter"
    if team == "aimodel": return "lab-lane"
    if team == "bench": return "bench-lane"
    if name == "tooling": return "zone-coordinator (tooling)"
    return "zone-coordinator"

def sub_role(at):
    at = at or "?"
    # 2026-10-25 v3 catalog: agents are named by role (and try); the served model comes from each call
    v3 = re.fullmatch(r"(request-lead|preflight-checker|port-mapper|test-writer|test-runner|comment-reviewer|change-reviewer"
                      r"|zone-coordinator|spec-guard|security-reviewer|integration-builder|repo-designer|repo-orchestrator)(-duel)?"
                      r"|(mechanical-coder|port-coder)-(\d|duel)", at)
    if v3:
        if v3.group(3):
            return ("coder:haiku" if v3.group(3) == "mechanical-coder" else "coder:port") + f"#{v3.group(4)}"
        base = {"preflight-checker": "preflight", "zone-coordinator": "zone-coordinator(sub)"}.get(v3.group(1), v3.group(1))
        return base + (v3.group(2) or "")
    for rx, r in ((r"^bilby-coordinate", "request-lead"), (r"^smythe-map", "port-mapper"),
                  (r"^(smythe|kong|newton|perkins|kinsta|simms|adams|ace)\d$", "specialist:\\1"),
                  (r"^smythe", "preflight"), (r"^tester", "test-writer"), (r"^runner", "test-runner"),
                  (r"^adams-comments", "comment-reviewer"), (r"^adams", "change-reviewer"),
                  (r"^bilby-haiku", "coder:haiku"), (r"^bilby-(sol|opus|sonnet|astra)", "coder:port"),
                  (r"^bilby-zone", "zone-coordinator(sub)"), (r"^bilby-mid", "aimodel-worker"),
                  (r"^workflow-subagent", "workflow-subagent"), (r"^(general-purpose|Explore|Plan)$", "ad-hoc builtin")):
        mm = re.match(rx, at)
        if mm: return mm.expand(r) if "\\1" in r else r
    return "other-sub:" + at

def attribute(f):
    rel = f[len(P) + 1:]
    parts = rel.split("/")
    proj = parts[0]
    if "/subagents/" in f:
        sid = parts[1]; aid = os.path.basename(f)[len("agent-"):-6]
        mt = f[:-6] + ".meta.json"
        meta = {}
        if os.path.exists(mt):
            try: meta = json.load(open(mt))
            except Exception: meta = {}
        at = meta.get("agentType", "?")
        kind = "sub"
    else:
        sid = parts[1][:-6]; aid = None; meta = {}; at = None; kind = "main"
    if sid in SID: team, name = SID[sid]
    else:
        m = re.search(r"devlop-team-([a-z]+)-", proj)
        team = (m[1] if m else None)
        if team in TEAMS: name = name_from_path(proj) or "?unregistered"
        else:
            short = re.sub(r"-\d{8}T\d{6}Z-\d+$", "", proj.replace("-Users-bob-", ""))
            team = "other"; name = short[:70]
    if kind == "main":
        role = main_role(team, name) if team != "other" and name != "?unregistered" else ("unregistered-session" if team != "other" else "other-session")
    else:
        role = sub_role(at)
    m = re.search(r"-(low|medium|high|xhigh|max)$", at or "")
    return dict(team=team, name=name, kind=kind, sid=sid, aid=aid, agent=at or name, role=role, meta=meta,
                agent_eff=m[1] if m else None)

def task_name(fp, desc):
    s = fp or ""
    for rx in (r"ledger/orders/([\w.-]+?)(?:-impl|-rework|-\d)?\.md", r"Request name:\s*[`*]*([\w.-]+)",
               r"request lead for (?:feature |request )?[`*]*([a-z0-9][\w.-]{3,})", r"\b(test-migration-[\w-]+)",
               r"unit/[\w-]+/([\w.-]+)", r"(?:feature|request)\s+[`*]*([a-z0-9]+-[\w.-]{3,})"):
        m = re.search(rx, s)
        if m: return m[1].strip("`*.,")
    return "desc:" + (desc or "?")[:60]

def main():
    recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
    seen = set()
    unpriced = collections.defaultdict(lambda: collections.defaultdict(int))  # norm_model -> calls and token counts
    Z = lambda: collections.defaultdict(float)
    by_role = collections.defaultdict(lambda: collections.defaultdict(float))
    by_rme = collections.defaultdict(lambda: collections.defaultdict(float))
    act = collections.defaultdict(Z); trig = collections.defaultdict(Z); carry = collections.defaultdict(Z)
    turns = collections.defaultdict(Z)
    floor_c = collections.defaultdict(Z)
    comp = collections.defaultdict(Z)
    per_team_period = collections.defaultdict(Z); per_role_period = collections.defaultdict(Z)
    hourly = collections.defaultdict(Z)
    proxycmp = collections.defaultdict(Z)
    results = collections.defaultdict(Z)
    floors = collections.defaultdict(list)
    runs = collections.defaultdict(list)  # role -> list of run dicts
    files_info = {}
    descs = collections.Counter()
    for r in recs:
        a = attribute(r["file"]); r["a"] = a
        role = a["role"]; team = a["team"]; key = (team, role)
        run_usd = 0.0; run_calls = 0; models = collections.Counter(); effs = collections.Counter()
        cold = 0
        tcalls = collections.OrderedDict()
        for c in r["calls"]:
            if c["id"] in seen: continue
            seen.add(c["id"])
            pkey = price_key(c["fam"], c["model"])
            if pkey is None:
                # No price for this model (its name is not in MODEL_PRICE_KEY and its family is not in PRICE): count it in
                # spend.json["unpriced"] so it stays visible, and keep it out of every usd total rather than
                # pricing it at zero.
                u = unpriced[norm_model(c["model"]) or "?"]
                u["calls"] += 1
                for k in ("inp", "w5", "w1", "rd", "out"): u[k] += c[k]
                continue
            prompt = c["inp"] + c["w5"] + c["w1"] + c["rd"]
            pi, p5, p1, pr, po = price(pkey, prompt)
            comps = dict(inp=c["inp"] * pi / 1e6, w5=c["w5"] * p5 / 1e6, w1=c["w1"] * p1 / 1e6, rd=c["rd"] * pr / 1e6, out=c["out"] * po / 1e6)
            usd = sum(comps.values())
            eff = c["eff"] or a["agent_eff"] or "?"
            per = period(c["t"])
            run_usd += usd; run_calls += 1; models[pkey] += usd; effs[eff] += 1
            br = by_role[key]; br["usd"] += usd; br["calls"] += 1; br["prompt_tok"] += prompt; br["out_tok"] += c["out"]
            for k, v in comps.items(): br["c_" + k] += v
            w = c["w5"] + c["w1"]
            if prompt > 20000 and w > 0.5 * prompt:
                cold += 1; br["cold_calls"] += 1; br["cold_usd"] += comps["w5"] + comps["w1"]
            bm = by_rme[(team, role, pkey, eff)]; bm["usd"] += usd; bm["calls"] += 1; bm["out_tok"] += c["out"]; bm["prompt_tok"] += prompt
            # activity
            acts = c["acts"] or ["(text-only / end of turn)"]
            for x in acts: act[key][x] += usd / len(acts)
            trig[key][c["trig"]] += usd
            # carry
            if c["carry"]:
                for k, v in c["carry"].items(): carry[key][k] += v
            # floor carry: floor tokens at this call's prefix price
            pre = comps["inp"] + comps["w5"] + comps["w1"] + comps["rd"]
            if prompt and r.get("floor"):
                floor_c[key]["floor_usd"] += pre * min(r["floor"], prompt) / prompt
            floor_c[key]["prefix_usd"] += pre
            per_team_period[(team, per)][pkey] += usd; per_team_period[(team, per)]["usd"] += usd
            per_role_period[(team, role, per)]["usd"] += usd; per_role_period[(team, role, per)]["calls"] += 1
            hr = datetime.fromtimestamp(c["t"]).strftime("%m-%d %H")
            hourly[hr][team] += usd; hourly[hr]["all"] += usd
            if c["t"] >= PROXY_START:
                pc = proxycmp[pkey]
                pc["inp"] += c["inp"]; pc["w5"] += c["w5"]; pc["w1"] += c["w1"]; pc["rd"] += c["rd"]; pc["out"] += c["out"]
                pc["usd"] += usd; pc["calls"] += 1
                if pkey == "haiku":
                    for th in (100_000, 200_000):
                        q = PRICE["haiku_big"] if prompt > th else PRICE["haiku"]
                        pc[f"usd_th{th//1000}k"] += (c["inp"] * q[0] + c["w5"] * q[1] + c["w1"] * q[2] + c["rd"] * q[3] + c["out"] * q[4]) / 1e6
                        if prompt > th: pc[f"big_calls_th{th//1000}k"] += 1
                q = PRICE[pkey] if pkey != "haiku" else price("haiku", prompt)
                pc["usd_proxy_method"] += (c["inp"] * q[0] + (c["w5"] + c["w1"]) * q[1] + c["rd"] * q[3] + c["out"] * q[4]) / 1e6
            # turns
            tk = c["turn"]
            if tk not in tcalls: tcalls[tk] = dict(trig=c["trig"], usd=0.0, calls=0, acts=set())
            tcalls[tk]["usd"] += usd; tcalls[tk]["calls"] += 1; tcalls[tk]["acts"].update(c["acts"])
        PROD = {"edit", "spawn", "bash:git-write", "bash:test", "bash:build", "message", "bash:script"}
        for tk, tv in tcalls.items():
            productive = bool(tv["acts"] & PROD)
            k2 = tv["trig"] + (" -> work" if productive else " -> check-only")
            turns[key][k2 + " usd"] += tv["usd"]; turns[key][k2 + " n"] += 1
        if run_calls:
            if r.get("floor"): floors[key].append(r["floor"])
            for t0, pre_t, post_t, trg in r["compactions"]:
                comp[key]["n"] += 1; comp[key]["pre_tok"] += pre_t or 0
            for k, v in (r.get("res") or {}).items(): results[key][k] += v
            m = max(models, key=models.get)
            runs[key].append(dict(file=r["file"], usd=run_usd, calls=run_calls, model=m, eff=effs.most_common(1)[0][0],
                                  t0=r["t0"], t1=r["t1"], minutes=((r["t1"] or 0) - (r["t0"] or 0)) / 60, commits=r["commits"],
                                  spawns=r["spawns"], cold=cold, aid=a["aid"], sid=a["sid"], parent=a["meta"].get("parentAgentId"),
                                  depth=a["meta"].get("spawnDepth"), desc=a["meta"].get("description"),
                                  task=task_name(r.get("first_prompt"), a["meta"].get("description")) if a["kind"] == "sub" else None,
                                  verdict=next((v for v in ("RESCOPE", "RED", "AMBER", "GREEN", "FAIL", "PASS") if re.search(rf"\b{v}\b", r.get("last_text") or "")), ""),
                                  name=a["name"], agent=a["agent"], period=period(r["t0"] or 0)))
            if role == "workflow-subagent" or role.startswith("other-sub") or role == "ad-hoc builtin": descs[(role, (a["meta"].get("description") or "?")[:50])] += 1
    # ---- tasks: roll subagent trees up to the depth-1 ancestor
    allruns = [x | dict(team=k[0], role=k[1]) for k, v in runs.items() for x in v]
    byaid = {(x["sid"], x["aid"]): x for x in allruns if x["aid"]}
    def root(x):
        seen_ = 0
        while x.get("parent") and (x["sid"], x["parent"]) in byaid and seen_ < 10:
            x = byaid[(x["sid"], x["parent"])]; seen_ += 1
        return x
    tasks = collections.defaultdict(lambda: dict(usd=0.0, runs=0, roles=collections.Counter(), roots=set(), t0=1e18, t1=0, team=None, lane=None, rootroles=collections.Counter(), verdicts=collections.Counter()))
    for x in allruns:
        if not x["aid"]: continue
        rt = root(x)
        tn = rt["task"] or "?"
        tk = (x["team"], rt["name"], tn)
        t = tasks[tk]; t["usd"] += x["usd"]; t["runs"] += 1; t["roles"][x["role"]] += x["usd"]
        t["roots"].add(rt["aid"]); t["t0"] = min(t["t0"], x["t0"] or 1e18); t["t1"] = max(t["t1"], x["t1"] or 0)
        t["team"] = x["team"]; t["lane"] = rt["name"]
        if x is rt: t["rootroles"][rt["role"]] += 1; t["verdicts"][rt["verdict"]] += 1
    # ---- write
    def rnd(d): return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in d.items()}
    out = dict(
        generated=datetime.now().isoformat(timespec="minutes"), haiku_big_threshold=HAIKU_BIG,
        periods=[(n, datetime.fromtimestamp(a).strftime("%m-%d %H:%M"), datetime.fromtimestamp(min(b, NOW)).strftime("%m-%d %H:%M")) for n, a, b in PERIODS],
        by_role={" | ".join(k): rnd(v) for k, v in sorted(by_role.items(), key=lambda kv: -kv[1]["usd"])},
        by_role_model_effort={" | ".join(k): rnd(v) for k, v in sorted(by_rme.items(), key=lambda kv: -kv[1]["usd"])},
        activity={" | ".join(k): rnd(dict(sorted(v.items(), key=lambda kv: -kv[1]))) for k, v in act.items()},
        trigger={" | ".join(k): rnd(v) for k, v in trig.items()},
        turns={" | ".join(k): rnd(v) for k, v in turns.items()},
        carry={" | ".join(k): rnd(dict(sorted(v.items(), key=lambda kv: -kv[1]))) for k, v in carry.items()},
        floor={" | ".join(k): rnd(v) | dict(floor_median=statistics.median(floors[k]) if floors[k] else None, runs=len(floors[k])) for k, v in floor_c.items()},
        compactions={" | ".join(k): rnd(v) for k, v in comp.items()},
        results={" | ".join(k): rnd(v) for k, v in results.items()},
        team_period={" | ".join(k): rnd(v) for k, v in per_team_period.items()},
        role_period={" | ".join(k): rnd(v) for k, v in per_role_period.items()},
        hourly={k: rnd(v) for k, v in sorted(hourly.items())},
        proxy_compare={k: rnd(v) for k, v in proxycmp.items()},
        unpriced={k: dict(v) for k, v in sorted(unpriced.items())},
        tasks=[dict(team=k[0], lane=k[1], task=k[2], usd=round(v["usd"], 2), runs=v["runs"], leads=len(v["roots"]),
                    hours=round((v["t1"] - v["t0"]) / 3600, 2) if v["t1"] else None, start=datetime.fromtimestamp(v["t0"]).strftime("%m-%d %H:%M") if v["t0"] < 1e17 else None,
                    period=period(v["t0"]) if v["t0"] < 1e17 else None,
                    roles=rnd(dict(v["roles"].most_common())), rootroles=dict(v["rootroles"]), verdicts=dict(v["verdicts"]))
               for k, v in sorted(tasks.items(), key=lambda kv: -kv[1]["usd"])],
        descs=[(k[0], k[1], n) for k, n in descs.most_common(60)],
        run_stats={" | ".join(k): dict(runs=len(v), usd_med=round(statistics.median([x["usd"] for x in v]), 3),
                                        min_med=round(statistics.median([x["minutes"] for x in v]), 1),
                                        calls_med=statistics.median([x["calls"] for x in v]),
                                        committed=round(sum(1 for x in v if x["commits"]) / len(v), 2),
                                        cold_med=statistics.median([x["cold"] for x in v]))
                   for k, v in runs.items()},
    )
    json.dump(out, open(os.path.join(HERE, "spend.json"), "w"), indent=1, default=list)
    pickle.dump(allruns, open(os.path.join(HERE, "runs.pkl"), "wb"))
    print("ok", len(seen), "calls", len(allruns), "runs", len(tasks), "tasks",
          sum(v["calls"] for v in unpriced.values()), "unpriced calls")

if __name__ == "__main__":
    main()
