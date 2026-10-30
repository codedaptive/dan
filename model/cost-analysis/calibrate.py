#!/usr/bin/env python3
"""calibrate.py: benchmark -> real-work calibration table.

One row per (seat, model, effort, harness, provider plan, era, window) over team-moot and team-aimodel subagent runs
in calls.pkl, which spend.py fills with calls from its START (2026-10-18 16:57) on. model is the run's most common
prices.price_key (the family for opus, sonnet, haiku, fable, sol, astra and luna; the candidate's own key otherwise,
terra included). window is the slices.csv test window and is set for team-moot runs only. A run with fewer than 2 priced calls is left out, and
a group with fewer than 3 runs gets no row. Measured columns come from the transcripts: calls.pkl for cost, tokens
and time, and each run's final report (final_report: its SubagentHandback message, else its last end_turn text)
for its outcome. Benchmark columns come from the AA exports (aa-dump.txt, aa-eval-pivot.csv) and
~/dev_docs/simple-machines-docs/shared/agent_catalog/models.csv. Also reads slices.csv (windows, eras, incidents)
and the subagent transcripts under ~/.claude/projects (final reports). Writes calibration.csv and effort-curve.txt
beside itself; calls with no price key are counted on an UNPRICED line, printed after "rows N" and written as the last
line of effort-curve.txt.

Seat classes (CLASS): judgment (request-lead, preflight-checker, change-reviewer, zone-coordinator), coder
(port-coder, mechanical-coder), doer (test-runner, port-mapper, test-writer, comment-reviewer), specialist
(gauntlet seats).
Eras by date: codex-cache-broken (before 10-24 00:18), mixed-plan (to 10-25 02:30), pro-only (after). For
team-moot runs, the latest slices.csv ERA row covering a run's start overrides its date era (era_of).
Run (from the repo root): python3 -I model/cost-analysis/spend.py && python3 -I model/cost-analysis/calibrate.py
"""
import csv, glob, json, os, pickle, re, statistics, sys, collections
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
import prices
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.expanduser("~/.claude/projects")
CACHE_FIX = agg.T("2026-10-24T00:18"); PRO_ONLY = agg.T("2026-10-25T02:30")
import math
def load_slices():
    """slices.csv rows as (window, start, end, note); an empty end is open-ended (1e18). Row kinds, by note:
    'ERA:' rows set the era of moot runs (era_of); 'sweep <role> -> <pair>' rows are test windows for that role's
    seat only (window_of); 'INCIDENT:' rows mark outside stalls, and moot runs overlapping one are left out
    (in_incident); 'TRIAL:' and 'NOTE:' rows are annotations that no code here acts on; every other row is a
    general test window (window_of)."""
    p = os.path.join(HERE, "slices.csv")
    if not os.path.exists(p): return []
    out = []
    for r in csv.DictReader(open(p)):
        out.append((r["window"], agg.T(r["start"]), agg.T(r["end"]) if r["end"] else 1e18, r.get("note") or ""))
    return out
SLICES = load_slices()
def window_of(t, seat=None):
    """The test window a run belongs to: its own seat's sweep row first, else a general row. Not ERA rows."""
    for n, a, b, note in SLICES:
        if a <= t < b and seat and note.startswith(f"sweep {seat} ->"): return n
    return next((n for n, a, b, note in SLICES if a <= t < b and not note.startswith(("ERA:", "sweep ", "INCIDENT:", "TRIAL:", "NOTE:"))), "")
def in_incident(t0, t1):
    """True if a run [t0, t1] overlaps an INCIDENT row (outside stalls such as the 10-26 04:34-07:53 billing notice).
    Such runs are left out of rates, cost and time: their outcome and minutes reflect the stall, not the model."""
    return any(note.startswith("INCIDENT:") and t0 < b and t1 > a for n, a, b, note in SLICES)
def era_of(t, team="moot"):
    """Base era by date, overridden by the latest ERA row covering t (CTX1, V2, ...). slices.csv is team-moot's,
    so ERA rows apply to moot runs only."""
    e = "codex-cache-broken" if t < CACHE_FIX else ("mixed-plan" if t < PRO_ONLY else "pro-only")
    for n, a, b, note in SLICES:
        if team == "moot" and note.startswith("ERA:") and a <= t < b: e = n
    return e
def wilson(k, n, z=1.96):
    if not n: return ("", "")
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round((c - h) / d, 3), round((c + h) / d, 3))

# ---------- seats
SEAT_OF = [(r"^(bilby-coordinate|request-lead(-fold)?$)", "request-lead"), (r"^(smythe-map|port-mapper$)", "port-mapper"),
           (r"^(smythe-(opus|sol|sonnet|haiku|luna)|preflight-checker(-fold)?$)", "preflight-checker"),
           (r"^(tester|test-writer$)", "test-writer"), (r"^(runner|test-runner$)", "test-runner"),
           (r"^(adams-comments|comment-reviewer)", "comment-reviewer"), (r"^(adams-(opus|sol|astra|sonnet|haiku)|change-reviewer$)", "change-reviewer"),
           (r"^(bilby-haiku|mechanical-coder-\d)", "mechanical-coder"), (r"^(bilby-(sol|opus|sonnet|astra)|port-coder-(\d|duel))", "port-coder"),
           (r"^(bilby-zone|zone-coordinator(-fold)?$)", "zone-coordinator"),
           (r"^(adams5|perkins5|kong5|smythe5|kinsta5|simms5|newton5|ace5|root-cause-investigator|user-guide-writer|math-expert|performance-specialist|accessibility-reviewer|visual-reviewer)$", "specialist")]
CLASS = {"request-lead": "judgment", "preflight-checker": "judgment", "change-reviewer": "judgment", "zone-coordinator": "judgment",
         "port-coder": "coder", "mechanical-coder": "coder", "test-runner": "doer", "port-mapper": "doer", "test-writer": "doer",
         "comment-reviewer": "doer", "specialist": "specialist"}
def seat_of(agent):
    for rx, s in SEAT_OF:
        if re.match(rx, agent or ""): return s
    return None

# ---------- outcome from the handback text
def outcome(seat, text):
    t = text or ""
    if seat == "request-lead":
        m = re.search(r"STATUS\W{0,6}(complete|blocked|rescope|failed|partial)", t, re.I)
        return m.group(1).lower() if m else ("complete" if re.search(r"\bPASS\b", t) else "?")
    if seat == "preflight-checker":
        m = re.search(r"VERDICT\W{0,6}(GREEN|AMBER|RED)", t) or re.search(r"\b(GREEN|AMBER|RED)\b", t)
        return m.group(1) if m else "?"
    if seat in ("change-reviewer", "comment-reviewer", "specialist"):
        if re.search(r"RESCOPE", t): return "RESCOPE"
        m = re.search(r"\b(PASS WITH FINDINGS|PASS|FAIL|GREEN|RED|AMBER)\b", t)
        return m.group(1) if m else "?"
    if seat in ("port-coder", "mechanical-coder", "test-writer"):
        # Judge by an explicit stop anywhere in the report, else by its opening: bare words such as "cannot" or
        # "refuses" also appear in successful reports, so they are not read as a stop.
        if re.search(r"\bBLOCKED\b|STATUS\W{0,6}blocked|\bblocked by\b|NOT CERTIFIED|permission denial|cannot proceed|could not (?:run|build|complete|proceed)|is blocked|are blocked|\bPARTIAL\b|NOT confirmed", t): return "blocked"
        head = t[:400]
        if re.search(r"(?i)\b(done|complete|completed|green|passes|passed|fixed|written|in place|applied|implemented|regenerated|ready)\b", head): return "complete"
        if re.search(r"(?i)\bblocked\b", head): return "blocked"
        return "?"
    if seat == "test-runner":
        m = re.search(r"\b(PASS|FAIL|ERROR|compile error)\b", t, re.I)
        return m.group(1).upper() if m else "?"
    return "?"

def final_report(f):
    """A subagent's report to its caller: the SubagentHandback message when it used the tool, else its last
    plain-text answer that ended the run (stop_reason end_turn). Both are read because many runs report in plain
    text: SubagentHandback is not offered in every run."""
    last_hb = None; last_text = None
    try:
        for l in open(f, errors="ignore"):
            if '"assistant"' not in l: continue
            if "SubagentHandback" in l and '"tool_use"' in l:
                d = json.loads(l)
                for b in (d.get("message") or {}).get("content") or []:
                    if isinstance(b, dict) and b.get("name") == "SubagentHandback": last_hb = json.dumps(b.get("input"))
            elif '"end_turn"' in l:
                d = json.loads(l); m = d.get("message") or {}
                if m.get("stop_reason") == "end_turn":
                    t = " ".join(b.get("text", "") for b in m.get("content") or [] if isinstance(b, dict) and b.get("type") == "text")
                    if t.strip(): last_text = t
    except (OSError, ValueError):
        return None
    return last_hb or last_text

def handbacks():
    out = {}
    for f in glob.glob(f"{P}/-Users-bob-devlop-team-*/*/subagents/*.jsonl"):
        r = final_report(f)
        if r: out[f] = r
    return out

# ---------- benchmark features
def bench():
    B = collections.defaultdict(dict)
    names = {"Claude Opus 5.5": "opus", "Claude Sonnet 5.5": "sonnet", "Claude Haiku 5.5": "haiku",
             "GPT-6.1 Sol": "sol", "GPT-6 Astra": "astra", "GPT-6 Luna": "luna"}
    for line in open(os.path.join(HERE, "aa-dump.txt"), errors="ignore"):
        m = re.match(r"(Claude Opus 5\.5|Claude Sonnet 5\.5|Claude Haiku 5\.5|GPT-6\.1 Sol|GPT-6 Astra|GPT-6 Luna) \((\w+)[,)].*?\t.*?\t.*?\t(\d+)$", line.strip())
        if m: B[(names[m[1]], m[2].lower())]["aa_index"] = m[3]
    for r in csv.DictReader(open(os.path.join(HERE, "aa-eval-pivot.csv"))):
        fam, eff = r["model"].strip().split("-", 1)
        for k, v in r.items():
            if k != "model": B[(fam, eff)]["aa_" + re.sub(r"\W+", "_", k.strip()).strip("_").lower()] = v
    cat = os.path.expanduser("~/dev_docs/simple-machines-docs/shared/agent_catalog/models.csv")
    for r in csv.DictReader(open(cat)):
        B[(r["family"], r["effort"])].update(csvcost_per_task=r["cost"], csv_minutes_per_task=r["minutes"])
    ca = {}  # coding agent index, max effort, own harness
    sec = None
    for line in open(os.path.join(HERE, "aa-dump.txt"), errors="ignore"):
        if line.startswith("#####"): sec = line; continue
        c = line.rstrip("\n").split("\t")
        if len(c) < 6 or not sec: continue
        fam = next((v for k, v in {"Opus 5.5 (max)": "opus", "Sonnet 5.5 (max)": "sonnet", "Haiku 5.5 (max)": "haiku",
                                   "GPT-6.1 Sol (max)": "sol", "GPT-6 Astra (max)": "astra", "GPT-6 Luna (max)": "luna"}.items() if c[1] == k), None)
        if not fam: continue
        key = {"Coding Agents - Index 2026": "ca_index_max", "Coding Agents - Cost per Task": "ca_usd_per_task_max",
               "Coding Agents - Token Usage": None, "Coding Agents - Turns": "ca_turns_per_task_max",
               "Coding Agents - Execution Time 2026": "ca_seconds_per_task_max", "Coding Agents - SWE-Atlas": "ca_codebase_qna_max"}
        for k, col in key.items():
            if k in sec:
                if col: ca.setdefault(fam, {})[col] = c[-1]
                else: ca.setdefault(fam, {})["ca_tokens_per_task_max"] = c[-1]
        if "Coding Agents - Cache Hit" in sec: ca.setdefault(fam, {})["ca_cache_hit_max"] = c[-1]
    return B, ca

def main():
    recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
    hb = handbacks()
    B, CA = bench()
    G = collections.defaultdict(list); seen = set(); unpriced = collections.Counter()
    for r in recs:
        if "/subagents/" not in r["file"]: continue
        a = agg.attribute(r["file"])
        if a["team"] not in ("moot", "aimodel"): continue
        seat = seat_of(a["agent"])
        if not seat: continue
        # Calls are priced through prices.price_key(fam, model): the candidate's key for a MiniLLM candidate, else the
        # family. A call with no key is counted per prices.norm_model in unpriced (the UNPRICED line of the printout
        # and effort-curve.txt) and left out of the run, never priced at zero. Counting happens before the size and
        # incident skips below, so every in-scope unpriced call is counted. A run's time, size and cache share are
        # measured over its priced calls only. keys[i] is the price key of cs[i]; the call records are not modified.
        cs = []; keys = []
        for c in r["calls"]:
            if c["id"] in seen: continue
            seen.add(c["id"])
            k = prices.price_key(c["fam"], c["model"])
            if k is None: unpriced[prices.norm_model(c["model"]) or "?"] += 1; continue
            cs.append(c); keys.append(k)
        if len(cs) < 2: continue
        fam = collections.Counter(keys).most_common(1)[0][0]
        eff = collections.Counter(c["eff"] for c in cs if c["eff"]).most_common(1)[0][0] if any(c["eff"] for c in cs) else (a["agent_eff"] or "?")
        t0 = cs[0]["t"]
        vendor = "codex" if fam in ("sol", "astra", "luna") else "claude"
        if a["team"] == "moot" and in_incident(t0, cs[-1]["t"]): continue
        era = era_of(t0, a["team"])
        # Claude families (opus, sonnet, haiku, fable) run on the claude-max/team plans and codex families (sol, astra,
        # luna) on the codex plans. Every other key is a MiniLLM candidate billed at list rate through the proxy, so its
        # plan is "api" (vendor stays "claude" for them; only plan reads it). terra is a codex model but goes here
        # because no codex plan is recorded for it.
        if vendor == "codex": plan = "plus+pro" if t0 < PRO_ONLY else "pro"
        elif fam in ("opus", "sonnet", "haiku", "fable"): plan = "claude-max/team"
        else: plan = "api"
        usd = 0.0; tok = 0; later_p = later_rd = 0
        for i, c in enumerate(cs):
            pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; p = agg.price(keys[i], pr)
            usd += (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6
            tok += pr + c["out"]
            if i: later_p += pr; later_rd += c["rd"]
        mins = (cs[-1]["t"] - t0) / 60
        G[(seat, fam, eff, "claude-code", plan, era, window_of(t0, seat) if a["team"] == "moot" else "")].append(dict(usd=usd, tok=tok, mins=mins, calls=len(cs), spc=mins * 60 / len(cs),
                                                                  cache=(later_rd / later_p) if later_p else None, outpc=sum(c["out"] for c in cs) / len(cs),
                                                                  asks=bool(re.search(r"\?\s*$|\b(ruling|decision|which (do|should)|please (confirm|decide|clarify))\b", (hb.get(r["file"]) or r.get("last_text") or "")[-600:], re.I)),
                                                                  out=outcome(seat, hb.get(r["file"])), hb=r["file"] in hb))
    rows = []
    for (seat, fam, eff, harness, plan, era, window), v in G.items():
        if len(v) < 3: continue
        oc = collections.Counter(x["out"] for x in v if x["hb"])
        n_hb = sum(oc.values())
        med = lambda k: round(statistics.median([x[k] for x in v]), 3)
        cache = [x["cache"] for x in v if x["cache"] is not None]
        row = dict(seat=seat, seat_class=CLASS[seat], model=fam, effort=eff, harness=harness, plan=plan, era=era, window=window, runs=len(v),
                   runs_with_report=n_hb, usd_per_run=med("usd"), tokens_per_run=med("tok"), minutes_per_run=med("mins"),
                   calls_per_run=med("calls"), sec_per_call=med("spc"), cached_share=round(statistics.median(cache), 3) if cache else "",
                   outcomes=json.dumps(dict(oc.most_common())))
        def rate(*keys): return round(sum(oc[k] for k in keys) / n_hb, 3) if n_hb else ""
        def ci(*keys): return "%s-%s" % wilson(sum(oc[k] for k in keys), n_hb) if n_hb else ""
        if seat == "request-lead": row.update(complete_rate=rate("complete"), blocked_rate=rate("blocked", "rescope"), stop_rate=rate("blocked", "rescope"), stop_ci95=ci("blocked", "rescope"))
        if seat == "preflight-checker": row.update(red_rate=rate("RED"), amber_rate=rate("AMBER"), green_rate=rate("GREEN"), stop_rate=rate("RED"), stop_ci95=ci("RED"))
        if seat in ("change-reviewer", "specialist", "comment-reviewer"): row.update(fail_rate=rate("FAIL", "RED"), rescope_rate=rate("RESCOPE"), pass_rate=rate("PASS", "PASS WITH FINDINGS", "GREEN"), stop_rate=rate("FAIL", "RED", "RESCOPE"), stop_ci95=ci("FAIL", "RED", "RESCOPE"))
        if seat in ("port-coder", "mechanical-coder", "test-writer"): row.update(complete_rate=rate("complete"), blocked_rate=rate("blocked"))
        row.update(B.get((fam, eff), {})); row.update(CA.get(fam, {}))
        rows.append(row)
    cols = []
    for r in rows:
        for k in r:
            if k not in cols: cols.append(k)
    rows.sort(key=lambda r: (r["seat_class"], r["seat"], r["model"], r["effort"], r["era"]))
    with open(os.path.join(HERE, "calibration.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    print("rows", len(rows))
    up = "UNPRICED (calls with no price key, left out of every run): " + (", ".join(f"{m} {n}" for m, n in unpriced.most_common()) or "none")
    print(up)
    # effort curve: per gating seat and model, the stop rate at each effort with 95% CI, printed for all eras
    # pooled and then for each of pro-only, mixed-plan and codex-cache-broken (ERA-row eras are counted in "all" only).
    # Models run opus, sonnet, haiku, sol, astra, luna first, then any other price key present, sorted. The UNPRICED
    # line is the file's last line.
    ORDER = ["low", "medium", "high", "xhigh", "max"]
    agg2 = collections.defaultdict(lambda: collections.Counter())
    for (seat, fam, eff, harness, plan, era, window), v in G.items():
        if seat not in ("request-lead", "preflight-checker", "change-reviewer"): continue
        stops = {"request-lead": ("blocked", "rescope"), "preflight-checker": ("RED",), "change-reviewer": ("FAIL", "RED", "RESCOPE")}[seat]
        for x in v:
            if not x["hb"]: continue
            for scope in ("all", era):
                c = agg2[(seat, fam, eff, scope)]; c["n"] += 1; c["stop"] += x["out"] in stops; c["usd"] += x["usd"]; c["mins"] += x["mins"]; c["outpc"] += x["outpc"]; c["asks"] += x["asks"]; c["long"] += x["mins"] >= 60
    lines = ["EFFORT CURVE (stop rate = lead blocked | pre-flight RED | reviewer FAIL/RED/RESCOPE), 95% Wilson CI; asks = report ends on a question or asks for a ruling/decision; out/call = output tokens per call (thinking included); >=60m = share of runs an hour or longer"]
    for seat in ("request-lead", "preflight-checker", "change-reviewer"):
        lines.append(f"\n== {seat}")
        FIRST = ("opus", "sonnet", "haiku", "sol", "astra", "luna")
        for fam in FIRST + tuple(sorted({k[1] for k in agg2 if k[1] not in FIRST})):
            for scope in ("all", "pro-only", "mixed-plan", "codex-cache-broken"):
                pts = [(e, agg2[(seat, fam, e, scope)]) for e in ORDER if agg2[(seat, fam, e, scope)]["n"]]
                if not pts: continue
                txt = "; ".join(f"{e}: {c['stop']/c['n']:.0%} [{wilson(c['stop'], c['n'])[0]:.0%}-{wilson(c['stop'], c['n'])[1]:.0%}] n={c['n']} ${c['usd']/c['n']:.2f} {c['mins']/c['n']:.1f}m asks {c['asks']/c['n']:.0%} out/call {c['outpc']/c['n']:.0f} >=60m {c['long']/c['n']:.0%}" for e, c in pts)
                lines.append(f"  {fam:6s} {scope:18s} {txt}")
    lines.append(up)
    open(os.path.join(HERE, "effort-curve.txt"), "w").write("\n".join(lines))

if __name__ == "__main__":
    main()
