#!/usr/bin/env python3
"""sweep.py (2026-10-25): walk the model/effort sweep in sweep-plan.json, one pair per role at a time.

  python3 -I spend.py && python3 -I sweep.py            # status: samples per role x pair, metrics, what is next
  python3 -I spend.py && python3 -I sweep.py --apply    # also switch every role whose current pair reached its target

Rounds: every pair of a role to targets[0] samples, then every pair to targets[1], and so on. A sample is a run in the
seat served by that model and effort, with a handback report, in the pro-only era, not started within
settle_minutes after a switch of that role. Switching edits roster.md (Claude line + Why) and routing.csv (primary),
runs make agents and make check-routing, installs the agents into team-moot, and logs the switch in slices.csv and
sweep-state.json. Roles with kind "session" are not switched here (use /model and /effort over tmux).
"""
import csv, json, os, pickle, re, subprocess, sys, collections, statistics
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agg
from calibrate import seat_of, outcome, handbacks, wilson, in_incident
HERE = os.path.dirname(os.path.abspath(__file__))
CAT = os.path.expanduser("~/dev_docs/simple-machines-docs/shared/agent_catalog")
TEAM_AGENTS = os.path.expanduser("~/devlop/team-moot/team/claude/agents")
PLAN = json.load(open(os.path.join(HERE, "sweep-plan.json")))
STATE_P = os.path.join(HERE, "sweep-state.json")
VER = {"sol": "6.1", "opus": "5.5", "sonnet": "5.5", "haiku": "5.5", "luna": "6.0", "astra": "6.0"}
STOPS = {"request-lead": ("blocked", "rescope"), "preflight-checker": ("RED",), "change-reviewer": ("FAIL", "RED", "RESCOPE")}

def now(): return datetime.now().timestamp()
def iso(t): return datetime.fromtimestamp(t).strftime("%Y-%m-%dT%H:%M:%S")

def load_state():
    if os.path.exists(STATE_P): return json.load(open(STATE_P))
    # first run: what is installed now (10-25)
    st = {"roles": {
        "R1": {"pair": 0, "round": 0, "switches": [["2026-10-25T11:53:22", "sol-6.1-xhigh"]]},
        "R2": {"pair": 0, "round": 0, "switches": [["2026-10-25T12:16:03", "sol-6.1-xhigh"]]},
        "R3": {"pair": 0, "round": 0, "switches": [["2026-10-25T12:46:47", "haiku-5.5-high"]]},
        "R4": {"pair": 0, "round": 0, "switches": [["2026-10-25T12:46:47", "haiku-5.5-high"]]}}}
    json.dump(st, open(STATE_P, "w"), indent=1); return st

def samples():
    """{seat: {pair token: [run dict]}} for subagent runs in team-moot since the plan's start."""
    recs = pickle.load(open(os.path.join(HERE, "calls.pkl"), "rb"))
    hb = handbacks(); since = agg.T(PLAN.get("baseline_since", PLAN["since"])); seen = set()
    S = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in recs:
        if "/subagents/" not in r["file"]: continue
        a = agg.attribute(r["file"])
        if a["team"] != "moot": continue
        seat = seat_of(a["agent"])
        cs = [c for c in r["calls"] if c["fam"] and c["id"] not in seen]
        for c in cs: seen.add(c["id"])
        if not seat or len(cs) < 2 or cs[0]["t"] < since: continue
        fam = collections.Counter(c["fam"] for c in cs).most_common(1)[0][0]
        effs = [c["eff"] for c in cs if c["eff"]]
        eff = collections.Counter(effs).most_common(1)[0][0] if effs else (a["agent_eff"] or "?")
        usd = 0.0; tok = 0
        for c in cs:
            pr = c["inp"] + c["w5"] + c["w1"] + c["rd"]; p = agg.price(c["fam"], pr)
            usd += (c["inp"] * p[0] + c["w5"] * p[1] + c["w1"] * p[2] + c["rd"] * p[3] + c["out"] * p[4]) / 1e6; tok += pr + c["out"]
        S[seat][f"{fam}-{VER.get(fam, '?')}-{eff}"].append(dict(t0=cs[0]["t"], t1=cs[-1]["t"], lane=a["name"], usd=usd, tok=tok, mins=(cs[-1]["t"] - cs[0]["t"]) / 60,
                                                              hb=r["file"] in hb, out=outcome(seat, hb.get(r["file"]))))
    return S

def counted(runs, switches, baseline=False):
    settle = PLAN["settle_minutes"] * 60
    if not baseline: runs = [x for x in runs if x["t0"] >= agg.T(PLAN["since"])]
    sw = [agg.T(t) for t, _ in switches]
    return [x for x in runs if x["hb"] and not any(0 <= x["t0"] - s < settle for s in sw) and not in_incident(x["t0"], x["t1"])]

def metrics(seat, runs):
    if not runs: return ""
    n = len(runs); stops = STOPS.get(seat)
    m = f"${statistics.median(x['usd'] for x in runs):.3f} {statistics.median(x['mins'] for x in runs):.1f}m {statistics.median(x['tok'] for x in runs)/1e6:.2f}M"
    if stops:
        k = sum(x["out"] in stops for x in runs); lo, hi = wilson(k, n)
        m = f"stop {k/n:.0%} [{lo:.0%}-{hi:.0%}] " + m
    return m

def set_pair(role, token, why):
    r = open(os.path.join(CAT, "roster.md")).read()
    pat = re.compile(rf"(## {re.escape(role)}\n(?:(?!\n## ).)*?\n)Claude: [^\n]*\nWhy: [^\n]*", re.S)
    r, n = pat.subn(lambda m: m.group(1) + f"Claude: {token}\nWhy: {why}", r, count=1)
    if n != 1: raise SystemExit(f"roster.md: no Claude/Why lines for {role}")
    open(os.path.join(CAT, "roster.md"), "w").write(r)
    rows = list(csv.reader(open(os.path.join(CAT, "routing.csv"))))
    hit = 0
    for x in rows[1:]:
        if x[0] == role and x[1] == "": x[5] = token; hit += 1
    if hit != 1: raise SystemExit(f"routing.csv: expected one row for {role}, found {hit}")
    with open(os.path.join(CAT, "routing.csv"), "w", newline="") as f: csv.writer(f, lineterminator="\n").writerows(rows)

def rebuild_install():
    for cmd in (["make", "agents", "MODE=direct"], ["make", "check-routing"]):
        p = subprocess.run(cmd, cwd=CAT, capture_output=True, text=True)
        if p.returncode: raise SystemExit(f"{' '.join(cmd)} failed:\n{p.stdout[-800:]}{p.stderr[-800:]}")
    build = os.path.join(CAT, "build", "claude")
    for f in os.listdir(build):
        if f.endswith(".md"):
            dst = os.path.join(TEAM_AGENTS, f)
            if not os.path.islink(dst): open(dst, "w").write(open(os.path.join(build, f)).read())   # links to the central build need no copy

def main():
    if PLAN.get("paused") and "--apply" in sys.argv:
        raise SystemExit("sweep is PAUSED: " + PLAN["paused"] + " (status only; no switches)")
    apply = "--apply" in sys.argv
    st = load_state(); S = samples(); targets = PLAN["targets"]
    out = [f"SWEEP STATUS {iso(now())}  targets {targets}  (n = counted samples; '*' = current pair)"]
    switched = []
    for R in PLAN["roles"]:
        rs = st["roles"][R["id"]]; seat = R["seat"]
        cnt = {p: counted(S[seat].get(p, []), rs["switches"]) for p in R["pairs"]}
        cnt.update({p: counted(S[seat].get(p, []), rs["switches"], baseline=True) for p in R["baselines"]})
        rnd = rs["round"]; cur = R["pairs"][rs["pair"]] if rnd < len(targets) else None
        out.append(f"\n{R['id']} {R['role']}  round {rnd + 1 if cur else 'done'}  target {targets[rnd] if cur else '-'}")
        for p in R["pairs"]:
            out.append(f"  {'*' if p == cur else ' '} {p:18s} n={len(cnt[p]):3d}  {metrics(seat, cnt[p])}")
        for p in R["baselines"]:
            out.append(f"    {p:18s} n={len(cnt[p]):3d}  {metrics(seat, cnt[p])}  (baseline)")
        if not cur: continue
        if len(cnt[cur]) < targets[rnd]:
            out.append(f"  -> keep {cur}: {len(cnt[cur])}/{targets[rnd]}"); continue
        # next pair below this round's target, else next round
        nxt = None; r2 = rnd
        while r2 < len(targets) and nxt is None:
            order = R["pairs"][rs["pair"] + 1:] + R["pairs"][:rs["pair"] + 1] if r2 == rnd else R["pairs"]
            nxt = next((p for p in order if len(cnt[p]) < targets[r2]), None)
            if nxt is None: r2 += 1
        if nxt is None:
            out.append(f"  -> {R['id']} complete: every pair has {targets[-1]}+ samples"); rs["round"] = len(targets); continue
        out.append(f"  -> switch {cur} -> {nxt} (round {r2 + 1}, target {targets[r2]})" + ("" if apply else "   [dry run: add --apply]"))
        if apply and R["kind"] == "agent":
            set_pair(R["role"], nxt, f"sweep {R['id']} round {r2 + 1} pair {nxt} from {iso(now())} (sweep-state.json, decisions-2026-10-25.md sweep)")
            rs["pair"] = R["pairs"].index(nxt); rs["round"] = r2; rs["switches"].append([iso(now()), nxt]); switched.append((R, nxt))
    if switched:
        rebuild_install()
        # close each switched role's open sweep row at the switch time, then add the new row (10-26)
        SP = os.path.join(HERE, "slices.csv"); t = iso(now())[:16]
        lines = open(SP).read().splitlines()
        ids = {R["id"] for R, _ in switched}
        for i, l in enumerate(lines[1:], 1):
            c = l.split(",", 3)
            if len(c) == 4 and c[2] == "" and c[3].startswith("sweep ") and c[0].split("-")[0] in ids:
                lines[i] = ",".join([c[0], c[1], t, c[3]])
        lines += [f"{R['id']}-{nxt},{t},,sweep {R['role']} -> {nxt}" for R, nxt in switched]
        open(SP, "w").write("\n".join(lines) + "\n")
        out.append(f"\nAPPLIED {len(switched)} switch(es); agents rebuilt, routing checked, installed in team-moot at {iso(now())}")
    json.dump(st, open(STATE_P, "w"), indent=1)
    open(os.path.join(HERE, "sweep-status.txt"), "w").write("\n".join(out))
    print("\n".join(out))

if __name__ == "__main__":
    main()
