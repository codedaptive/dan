"""Opus ceiling run (Bob, 2026-10-28): every request-path subagent role on Opus at one effort, the reviewers fixed.
  python3 -I ceiling.py medium|high|xhigh [--apply]   switch to that step (dry run without --apply)
  python3 -I ceiling.py restore [--apply]              put back roster.md + routing.csv as committed at BASE (tag)
Fixed (the measuring stick, untouched): change-reviewer, comment-reviewer(+duel), spec-guard, security-reviewer,
integration-builder, repo-orchestrator, repo-designer, zone-coordinator(+fold) (sessions; moot.toml sets their models).
Fallbacks are left as they are. Applies to the catalog build; moot sees it through its links (forge keeps copies and
is not refreshed). Logs a TRIAL row in slices.csv on --apply."""
import os, re, sys, subprocess, datetime
CAT = os.path.expanduser("~/dev_docs/simple-machines-docs/shared/agent_catalog")
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "ceiling-base-2026-10-28"   # git tag on the catalog commit before the run
ROLES = ["request-lead", "request-lead-fold", "preflight-checker", "preflight-checker-fold", "port-mapper", "test-runner",
         "test-writer", "port-coder", "mechanical-coder", "root-cause-investigator", "user-guide-writer", "math-expert",
         "performance-specialist", "accessibility-reviewer", "visual-reviewer",
         "zone-coordinator", "zone-coordinator-fold", "comment-reviewer", "integration-builder"]   # full scope (Bob 10-28 23:3x); moot.toml lane_model/lane_effort, lane_class.fold and Nagatha set by hand
TRIES = {"port-coder": 3, "mechanical-coder": 3}
def run(*c): return subprocess.run(c, cwd=CAT, capture_output=True, text=True)
step, apply = sys.argv[1], "--apply" in sys.argv
if step == "restore":
    print("restore roster.md + routing.csv from", BASE)
    if apply:
        for f in ("roster.md", "routing.csv"): run("git", "checkout", BASE, "--", f)
        # the duel agent is rebuilt by make agents; re-link it into moot (removed during the run)
        os.makedirs(os.path.expanduser("~/devlop/team-moot/team/claude/agents"), exist_ok=True)
else:
    tok = f"opus-5.5-{step}"; r = open(f"{CAT}/roster.md").read(); changed = []
    for role in ROLES:
        # coder tries must be distinct levels: escalate within Opus from the step's effort
        ladder = {"medium": ["medium", "high", "xhigh"], "high": ["high", "xhigh", "max"], "xhigh": ["xhigh", "max"]}[step]
        line = ", ".join(f"opus-5.5-{e}" for e in ladder[:TRIES[role]]) if role in TRIES else tok
        pat = re.compile(rf"(## {re.escape(role)}\n(?:(?!\n## ).)*?\n)Claude: [^\n]*\n(?:Why: [^\n]*\n)?", re.S)
        r, n = pat.subn(lambda m: m.group(1) + f"Claude: {line}\nWhy: Opus ceiling run, step {step} (Bob 2026-10-28); restore with ceiling.py restore.\n", r, count=1)
        if n: changed.append(role)
    print(f"step {step}: {len(changed)} roles -> {tok}: {', '.join(changed)}")
    if apply:
        open(f"{CAT}/roster.md", "w").write(r)
        rows = [l.split(",") for l in open(f"{CAT}/routing.csv").read().splitlines()]
        for x in rows[1:]:
            if x[0] in changed:
                if x[0] in TRIES and x[1].isdigit():
                    lad = {"medium": ["medium", "high", "xhigh"], "high": ["high", "xhigh", "max"], "xhigh": ["xhigh", "max", "max"]}[step]
                    x[5] = f"opus-5.5-{lad[int(x[1]) - 1]}"
                elif x[1] in ("", "duel") or x[0] not in TRIES: x[5] = tok
        open(f"{CAT}/routing.csv", "w").write("\n".join(",".join(x) for x in rows) + "\n")
if apply:
    for c in (["make", "agents", "MODE=direct"], ["make", "check-routing"]):
        p = run(*c)
        if p.returncode: sys.exit(f"{' '.join(c)} failed:\n{p.stdout[-600:]}{p.stderr[-600:]}")
    print(run("make", "check-routing").stdout.strip().splitlines()[-1])
    A = os.path.expanduser("~/devlop/team-moot/team/claude/agents")
    for f in os.listdir(f"{CAT}/build/claude"):
        if not os.path.exists(f"{A}/{f}"): os.symlink(f"{CAT}/build/claude/{f}", f"{A}/{f}")
    for f in os.listdir(A):
        if os.path.islink(f"{A}/{f}") and not os.path.exists(f"{A}/{f}"): os.remove(f"{A}/{f}")
    t = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M")
    with open(os.path.join(HERE, "slices.csv"), "a") as f:
        f.write(f"CEIL-{step},{t},,TRIAL: Opus ceiling step {step}; request-path roles on Opus {step}; reviewers, Kong, Perkins, sessions fixed\n" if step != "restore"
                else f"CEIL-END,{t},,NOTE: Opus ceiling run ended; roster restored to {BASE}\n")
    print("applied at", t)
