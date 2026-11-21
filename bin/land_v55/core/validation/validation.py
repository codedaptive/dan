# The validation section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-5).
# Over 150 lines until land-5 splits it into one file per symbol: land-2 moved the section whole.
# The entry imports these too; the lines here let scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_program_modules.program_modules and codeteam_runner_jobs.runner_jobs this file uses.
import codeteam_program_modules
import codeteam_runner_jobs

# ---------------------------------------------------------------- Stage 6 validation in a permanent clone
#
# [land.alphallm] host, path, suite and toolchain select a remote tier; [land.validate] selects a local tier.
# Push the commit into refs/codeteam/check/<first 12 hash characters> and run land-check there. Stage 6 records per-test outcomes
# in validation-results.jsonl; migrate check keeps its own results.jsonl rows.

REMOTE_CHECK = r"""#!/bin/sh
# codeteam land-check (installed by codeteam-land alpha-install): validation on one landing hash.
# usage: land-check <hash> <suite command> <toolchain-fingerprint-command> <expected fingerprint>
h=$1; suite=$2; fp_cmd=$3; want=$4
# Slow-compile survey (Bob, 2026-11-07): Swift warns for each function or expression over the limit, in the log.
[ -f "$HOME/land-slow.xcconfig" ] && export XCODE_XCCONFIG_FILE="$HOME/land-slow.xcconfig"
# ssh runs this with a bare PATH: rustup's toolchain first (it shadows Homebrew's rust), then Homebrew.
export PATH="$HOME/.cargo/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
got=$(sh -c "$fp_cmd" 2>&1 | shasum | cut -c1-16)
if [ "$got" != "$want" ]; then
  printf '{"hash":"%s","result":"toolchain","detail":"toolchain differs from the main Mac (%s != %s): %s"}\n' \
    "$h" "$got" "$want" "$(sh -c "$fp_cmd" 2>&1 | tr '\n"' ' _' | cut -c1-300)"
  exit 2
fi
keep=""; for k in $LAND_KEEP; do keep="$keep -e $k"; done     # untracked inputs a suite needs (model weights)
build="-e cargo-target -e target -e .build -e .codegraph -e node_modules"    # warm build output, kept
# Python's bytecode caches are ignored files, which `git clean -fd` keeps, so a test that reads the tree saw the last
# run's (Orc-Aimodel #4014, D367): they go at each checkout, outside the kept folders, and the suite writes none.
export PYTHONDONTWRITEBYTECODE=1
git checkout -q -f --detach "$h" && git clean -q -fd $build $keep &&
  git clean -q -fdx $build -e DerivedData $keep -- ':(glob)**/__pycache__/' ':(glob)**/*.pyc' || {
  printf '{"hash":"%s","result":"error","detail":"checkout failed"}\n' "$h"; exit 2; }
t0=$(date +%s)
mkdir -p "$HOME/land-check-logs"
log="$HOME/land-check-logs/$h.log"
hung=$(mktemp)
sh -c "$suite" > "$log" 2>&1 & pid=$!
python3 - "$pid" "$log" "$hung" <<'PY' &
import collections
import os
import signal
import subprocess
import sys
import time

pid = int(sys.argv[1])
window = float(os.environ.get("CODETEAM_HANG_WINDOW", "600"))
pct = float(os.environ.get("CODETEAM_HANG_CPU_PCT", "1"))

def snapshot():
    rows = {}
    for line in subprocess.check_output(["ps", "-axo", "pid=,ppid=,time="], text=True).splitlines():
        child, parent, cpu = line.split()
        days, sep, clock = cpu.rpartition("-")
        seconds = 0.0
        for part in (clock if sep else cpu).split(":"):
            seconds = seconds * 60 + float(part)
        rows[int(child)] = (int(parent), seconds + (int(days) * 86400 if sep else 0))
    tree = {pid}
    while True:
        children = {child for child, (parent, _) in rows.items() if parent in tree}
        if children <= tree:
            return {child: rows[child][1] for child in tree if child in rows}
        tree.update(children)

last_cpu = snapshot()
total = sum(last_cpu.values())
started = changed = time.monotonic()
size = os.path.getsize(sys.argv[2])
samples = collections.deque([(started, total)])
while pid in last_cpu:
    time.sleep(15)
    cpu = snapshot()
    if pid not in cpu:
        break
    total += sum(max(0, seconds - last_cpu.get(child, 0)) for child, seconds in cpu.items())
    last_cpu = cpu
    tick = time.monotonic()
    grown = os.path.getsize(sys.argv[2])
    if grown != size:
        size, changed = grown, tick
    samples.append((tick, total))
    while len(samples) > 1 and samples[1][0] <= tick - window:
        samples.popleft()
    elapsed = tick - samples[0][0]
    if tick - changed < window or elapsed < window or total - samples[0][1] >= elapsed * pct / 100:
        continue
    # Mark before killing so the waiting shell can distinguish a hang from another failure.
    with open(sys.argv[3], "w") as mark:
        mark.write("hung")
    for child in [child for child in cpu if child != pid] + [pid]:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass
    break
PY
watcher=$!
wait "$pid"; rc=$?
kill "$watcher" 2>/dev/null
wait "$watcher" 2>/dev/null
tail_=$(tail -60 "$log" | tr '\n"\\' '|_/' | tr -d '\000-\037' | cut -c1-6000)
if [ -s "$hung" ]; then r=hung; elif [ $rc -eq 0 ]; then r=pass; else r=fail; fi
printf '{"hash":"%s","result":"%s","seconds":%s,"tail":"%s"}\n' "$h" "$r" "$(( $(date +%s) - t0 ))" "$tail_"
rm -f "$hung"
"""


def alpha_cfg(team):
    """The validation tier: [land.alphallm] remotely or [land.validate] locally, defaulting to a local validation suite
    at the build queue's full class."""
    a = team.cfg.get("alphallm") or team.cfg.get("validate") or {}
    if not a and "land" in team.m:
        # Keep validation separate from the work order and recheck trees so later landings cannot change its inputs.
        a = {"local": True, "path": str(team.dir / "validate"), "toolchain": ["true"], "steps": True,
             "suite": f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))} "
                      f"{shlex.quote(str(team.manifest))} validate-suite"}
    if a.get("local") and not a.get("host"):
        a = {**a, "host": "local"}
    if a.get("local") and a.get("path"):
        a = {**a, "path": os.path.expanduser(a["path"])}
    if not a.get("host") or not a.get("path") or not a.get("suite"):
        return None
    return a


def toolchain_cmd(a):
    return "; ".join(a.get("toolchain", ["xcodebuild -version", "rustc --version", "python3 --version"]))


def toolchain_fp(a):
    # The same PATH order land-check uses on alphallm: rustup's toolchain, then Homebrew.
    path = f"{Path.home() / '.cargo' / 'bin'}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    # One stream, stderr into stdout, as land-check hashes `sh -c "$fp_cmd" 2>&1` (problem 8: stdout then stderr
    # never matched a tool that writes to both, such as swift --version).
    r = subprocess.run(["sh", "-c", toolchain_cmd(a)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       env=dict(os.environ, PATH=path + ":" + os.environ.get("PATH", "")))
    import hashlib
    return hashlib.sha1(r.stdout).hexdigest()[:16]


def ssh(a, cmd, timeout=None, input=None):
    """One command on the validation machine. The time limit is /usr/bin/timeout's, inside codeteam-own, so ssh itself is
    ended at the limit; the caller's own limit, a little longer, is only a backstop."""
    limit = ["/usr/bin/timeout", str(int(timeout))] if timeout else []
    return subprocess.run([OWN, *limit, "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o",
                           "ServerAliveInterval=30", a["host"], cmd], capture_output=True, text=True, input=input,
                          timeout=timeout + 60 if timeout else None)


def land_check_digest() -> str:
    # Hash the script itself: a hand-bumped version can be forgotten when its argument contract changes.
    return hashlib.sha256(REMOTE_CHECK.encode()).hexdigest()


def installed_land_check_digest(a: dict) -> str:
    if a.get("local"):
        try:
            return hashlib.sha256(Path(a["path"], ".git", "land-check").read_bytes()).hexdigest()
        except FileNotFoundError:
            return ""
    return ssh(a, "shasum -a 256 ~/bin/land-check 2>/dev/null | cut -c1-64", timeout=60).stdout.strip()


def install_land_check(team: Team, a: dict) -> str | None:
    try:
        if a.get("local"):                           # a clone on this machine (teams without alphallm)
            if not Path(a["path"], ".git").exists():
                r = git(team.repo, "clone", "-q", "--shared", "--no-checkout", str(team.repo), a["path"], check=False)
                if r.returncode:
                    return r.stderr.strip()
                codeteam_tm.exclude([Path(a["path"])])    # the validation clone and its builds (Q-58)
            root_links(team, a["path"])
            tmp = Path(a["path"], ".git", "land-check.new")  # rename so a running shell keeps reading its copy
            tmp.write_text(REMOTE_CHECK)
            os.replace(tmp, Path(a["path"], ".git", "land-check"))
            return None
        r = ssh(a, f"mkdir -p ~/bin && cat > ~/bin/land-check.new && chmod +x ~/bin/land-check.new && "
                   f"mv ~/bin/land-check.new ~/bin/land-check && cd {a['path']} && git rev-parse --git-dir",
                timeout=60, input=REMOTE_CHECK)
        if r.returncode:
            return r.stderr.strip()
        ms = int(a.get("slow_ms", 0))
        conf = (f"OTHER_SWIFT_FLAGS = $(inherited) -Xfrontend -warn-long-function-bodies={ms} "
                f"-Xfrontend -warn-long-expression-type-checking={ms}\n") if ms else ""
        ssh(a, "cat > ~/land-slow.xcconfig.new && mv ~/land-slow.xcconfig.new ~/land-slow.xcconfig" if ms
            else "rm -f ~/land-slow.xcconfig", timeout=60, input=conf)
        return None
    except (OSError, SystemExit, subprocess.TimeoutExpired) as ex:
        return str(ex)


def ensure_land_check(team: Team, a: dict) -> str | None:
    try:
        if installed_land_check_digest(a) == land_check_digest():
            return None
    except (Exception, SystemExit):
        pass                                        # an unreadable installed copy also needs reinstalling
    error = install_land_check(team, a)
    if error is None:
        return None
    return (f"Installed land-check is stale (differs from this codeteam-land's) and could not be reinstalled: "
            f"{error!r}. Manual fix: codeteam-land {team.manifest} alpha-install")


def cmd_alpha_install(team, args):
    a = alpha_cfg(team) or die("no [land.alphallm] host, path and suite in the manifest")
    error = install_land_check(team, a)
    if error is not None:
        die(f"alpha-install failed: {error}")
    if a.get("local"):
        print(f"installed land-check in {a['path']}")
        return
    print(f"installed ~/bin/land-check on {a['host']}; clone {a['path']} ok")


def clone_shell_path(path: str) -> str:
    # Remote manifests use ~/...; quote the suffix without suppressing the remote home's expansion.
    return '"$HOME"/' + shlex.quote(path[2:]) if path.startswith("~/") else shlex.quote(path)


def run_land_check(team: Team, a: dict, h: str, group: str) -> dict:
    """Run the installed land-check and decode its final result line."""
    suite = a["suite"].replace("{zones}", " ".join(shlex.quote(d) for ds in team.zones.values() for d in ds))
    keep = " ".join(a.get("keep", []))
    # ssh does not inherit the local team environment: pass the hang rule and selected group explicitly.
    settings = " ".join(f"{key}={shlex.quote(value)}" for key, value in hang_settings(team.cfg).items())
    # GROUP as well as CODETEAM_TEST_GROUP, as Stage 2 sets both: a repo Makefile's test-one reads GROUP (moot's
    # scripts/moot-test: TEST_GROUP=${GROUP:-unit}), so without it Stage 6 ran moot's unit tests (Bob, Q-57, D360).
    # CARGO_INCREMENTAL=0 as team_env sets it, which ssh does not carry; for the same reason a remote tier also gets
    # CODETEAM_KINDS_BY_NAME=1 when the team's switch is on (D495), and nothing added when it is off.
    kinds = "CODETEAM_KINDS_BY_NAME=1 " if not a.get("local") and kinds_by_name(getattr(team, "m", {}).get("env", {})) else ""
    cmd = (f"cd {clone_shell_path(a['path'])} && LAND_KEEP={shlex.quote(keep)} GROUP={shlex.quote(group)} "
           f"CODETEAM_TEST_GROUP={shlex.quote(group)} CARGO_INCREMENTAL=0 {kinds}"
           f"{'' if a.get('local') else settings + ' '}~/bin/land-check {h} {shlex.quote(suite)} "
           f"{shlex.quote(toolchain_cmd(a))} {toolchain_fp(a)}")
    if a.get("local"):
        cmd = cmd.replace("~/bin/land-check", "sh .git/land-check", 1)
        # No machine-wide lock: each repo's local suite starts when it has a commit to validate (Bob, 2026-11-20, D614;
        # a test proves an outcome, never how fast, rule 11, so suites of different repos need not wait on each other).
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           env=dict(team_env(team, group=None), **a.get("remote_env", {})))
    else:
        r = ssh(a, cmd)
    line = (r.stdout.strip().splitlines() or [""])[-1]
    return json.loads(line, strict=False) if line.startswith("{") else {"hash": h, "result": "error",
                                                              "detail": (r.stdout + r.stderr)[-300:]
                                                              or ("ssh timed out" if r.returncode == 124 else "")}


def check_at(team: Team, a: dict, h: str, group: str, before: Callable | None = None) -> dict:
    """Push h, ensure land-check is current, then run the tier; the caller owns recording the result."""
    # Only install_land_check makes a local tier's clone: install first when it is missing, or the push below fails
    # on every run and the clone is never made (D389, Orc-Codeteam-jj #4075).
    if a.get("local") and not Path(a["path"], ".git").exists() and (detail := ensure_land_check(team, a)) is not None:
        return {"hash": h, "result": "toolchain", "detail": detail, "time": now()}
    dest = a["path"] if a.get("local") else f"{a['host']}:{a['path']}"
    # --no-verify: a transport to codeteam's own check clone, not a push of the product (its pre-push gates and LFS
    # upload are for GitHub).
    push = git(team.repo, "push", "-q", "--force", "--no-verify", dest, f"{h}:refs/codeteam/check/{h[:12]}", check=False)
    if push.returncode:
        res = {"hash": h, "result": "error", "detail": f"push to {a['host']} failed: {push.stderr.strip()[:300]}"}
    elif (detail := ensure_land_check(team, a)) is not None:
        res = {"hash": h, "result": "toolchain", "detail": detail}
    else:
        disk = before(team, a) if before else None
        res = run_land_check(team, a, h, group)
        if disk is not None:
            res["disk"] = disk
    return res | {"time": now()}


def alpha_check(team: Team, a: dict, h: str) -> dict:
    """Migrate's check uses the validation tier but appends only its own results.jsonl row."""
    res = check_at(team, a, h, "validation")
    with (team.dir / "results.jsonl").open("a") as file:
        file.write(json.dumps(res) + "\n")
    return res


SLOW_RE = re.compile(r"^(?P<path>[^:\s]+\.swift):(?P<line>\d+):(?P<col>\d+): warning: (?P<what>.+?) took (?P<ms>\d+)ms to type-check")


def slow_site(path, line, what):
    """A site's identity from one survey to the next: a named function by file and name (an edit above it moves its
    line); an expression or a closure by file, line and text."""
    return (path, what) if "'" in what else (path, line, what)


def slow_new(rows, prev_rows, reported, changed, seen=frozenset()):
    """The sites new to the code (Orc-Moot #3929, 2026-11-12): over the line now, and either in a file the work landed
    since the last survey changed and never over the line in any survey before, or over the line in two surveys
    running and never reported. A run type-checks only what it rebuilds, so a site can be missing from one survey and
    back in the next with the same time (moot: ConvergenceKit's hpkeMalformedAndCrossRoleInputsReject, 869 ms both
    times, Orc-Moot #3930); that is not new code. changed: the files changed since the last survey, or None when that
    is not known. seen: every site over the line in any survey so far."""
    prev = {slow_site(*r[:3]) for r in prev_rows}
    new = []
    for r in rows:
        site = slow_site(*r[:3])
        if changed is not None and r[0] in changed:
            fresh = site not in prev and site not in seen
        else:
            fresh = site in prev and site not in reported
        if fresh:
            new.append(r)
    return new


def slow_previous(team, h):
    """(last survey's commit or None, its rows, the sites already reported, every site seen over the line) from
    <team>/land/slow-compile.json. The first format was a bare list of rows: its commit is the last validation that
    could have surveyed, and every site in it counts as reported and seen, so the first survey under the new rule names
    only what is new to the code."""
    p = team.dir / "slow-compile.json"
    data = json.loads(p.read_text()) if p.exists() else {}
    if isinstance(data, list):
        prev = next((row["commit"] for row in reversed(validation_rows(team))
                     if row.get("result") in ("pass", "fail") and row.get("commit") != h), None)
        sites = {slow_site(*r[:3]) for r in data}
        return prev, data, sites, set(sites)
    rows = data.get("rows", [])
    reported = {tuple(x) for x in data.get("reported", [])}
    seen = {tuple(x) for x in data.get("seen", [])} | {slow_site(*r[:3]) for r in rows} | reported
    return data.get("commit"), rows, reported, seen


def slow_changed(team, prev, h):
    if not prev:
        return None
    r = git(team.repo, "diff", "--name-only", prev, h, check=False)
    return set(r.stdout.split()) if r.returncode == 0 else None


def slow_report(team, a, h):
    """The slow-compile survey of one validation run on alphallm: every Swift function or expression over [land.alphallm]
    slow_ms, from the run's log; written to <team>/land/slow-compile.md (worst first, one row per site) and, when
    sites are new to the code (slow_new), a NOTE to the orchestrator. Code to review for compile speed, not failures."""
    r = ssh(a, f"grep -h 'ms to type-check' ~/land-check-logs/{h}.log 2>/dev/null | sort -u", timeout=300)
    sites = {}
    root = a["path"].rstrip("/").replace("~", "")
    for line in r.stdout.splitlines():
        m = SLOW_RE.match(line.strip())
        if not m:
            continue
        path = m["path"]
        for cut in ("/^src/", "/landing/mootx01-ee/", root + "/"):
            if cut in path:
                path = path.split(cut, 1)[1]
                break
        key = (path, int(m["line"]), m["what"])
        sites[key] = max(sites.get(key, 0), int(m["ms"]))
    prev, prev_rows, reported, seen = slow_previous(team, h)
    rows = sorted(([*k, v] for k, v in sites.items()), key=lambda x: -x[3])
    new = slow_new(rows, prev_rows, reported, slow_changed(team, prev, h), seen)
    reported |= {slow_site(*r[:3]) for r in new}
    seen |= {slow_site(*r[:3]) for r in rows}
    (team.dir / "slow-compile.json").write_text(json.dumps({
        "commit": h, "rows": rows, "reported": sorted(map(list, reported), key=str),
        "seen": sorted(map(list, seen), key=str)}) + "\n")

    def table(rs):
        return ["| ms | Zone | Where | What |", "|---|---|---|---|"] + [
            f"| {ms} | {zone_of_file(team, path) or '-'} | `{path}:{ln}` | {what} |" for path, ln, what, ms in rs]
    lines = [f"# Slow to compile: Swift code over {a.get('slow_ms')} ms to type-check",
             f"", f"Validation of landing {h[:10]} on alphallm, {now()}. Review these for compile speed (spec: "
             "Bob, 2026-11-07); they are not failures.", ""]
    if new:
        lines += [f"## New to the code ({len(new)})", "", "In a file changed since the last survey"
                  + (f" ({prev[:10]})" if prev else "") + " and not over the line in it, or over the line in two "
                  "surveys running for the first time.", "", *table(new), "", f"## All ({len(rows)})", ""]
    (team.dir / "slow-compile.md").write_text("\n".join(lines + table(rows)) + "\n")
    if new:
        top = "; ".join(f"{p}:{l} {w} {m}ms" for p, l, w, m in new[:5])
        team.notify(team.c("orchestrator", "orc"), "NOTE",
                    f"Slow-compile survey (alphallm validation {h[:10]}): {len(new)} Swift site(s) new to the code "
                    f"over {a.get('slow_ms')} ms to type-check (in a file changed since the last survey, or over in "
                    f"two surveys running), {len(rows)} in all. Worst new: {top}. Report: "
                    f"{team.dir / 'slow-compile.md'}. Route each to its zone as review work when it suits.")


def validation_rows(team: Team) -> list[dict]:
    path = team.dir / "validation-results.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def last_validated(rows: list[dict]) -> str | None:
    return next((row["commit"] for row in reversed(rows) if row["result"] in ("pass", "fail", "hung")), None)


def stage6_target(team: Team) -> str | None:
    """The commit validation tests next: under [land] v55 the base's tip (each publish moves it, §10); otherwise the
    newest landing commit no pending recheck holds."""
    if team.v55:
        return out(team.repo, "rev-parse", team.m.get("base", "main"))
    # Migration holds this lock through the move record, refs and recheck line; read them as one snapshot.
    with Lock(team):
        T = move_tip(team)
        rows = read_recheck(team)
        commits = out(team.repo, "rev-list", "--first-parent", team.landing).splitlines()
        move = next((row for row in rows if row.get("move") is True), None)
        if T is not None and (move is None or "done" not in move):
            return None
        try:
            return rechecked_commit(commits, [row["M"] for row in rows if "done" not in row], T, ancestry(team),
                                    set_inner_commits(team))
        except PromotionRefused as ex:
            # Undecidable ancestry holds validation; raised, it would end the runner and launchd would loop it.
            print(f"Stage 6 holds: {ex}", file=sys.stderr, flush=True)
            return None


def rechecked_commit(commits: list[str], pending: list[str], T: str | None,
                     is_ancestor: Callable[[str, str], bool], inner: set[str] = frozenset()) -> str | None:
    """The newest landing commit with no pending recheck at or before it; never one inside a --with set (D368)."""
    for C in commits:
        if T is not None and not is_ancestor(T, C):
            break
        if C not in inner and not any(is_ancestor(M, C) for M in pending):
            return C
        if C == T:
            break
    return None


def validate_due(rows: list[dict], target: str | None, now_ts: float, retry_s: float) -> bool:
    if target is None or target == last_validated(rows):
        return False
    latest = next((row for row in reversed(rows) if row["commit"] == target), None)
    return not (latest and latest["result"] in ("error", "toolchain")
                and now_ts - dt.datetime.fromisoformat(latest["time"]).timestamp() < retry_s)


def validation_tests(res: dict, steps_log: str | None, open_names: list[str]) -> list[dict]:
    suite = {"name": "suite", "result": res["result"], "seconds": res.get("seconds")}
    if steps_log is not None:
        tests = [{"name": match[2], "result": match[1].lower(), "seconds": float(match[3])}
                 for line in steps_log.splitlines()
                 if (match := re.fullmatch(r"(PASS|FAIL|HUNG) (.+) \((\d+) s\)", line))]
        if res["result"] in ("fail", "hung") and not any(test["result"] == res["result"] for test in tests):
            tests.append(suite)
        return tests
    return team_validation_tests(res, open_names)


def team_validation_tests(res: dict, open_names: list[str]) -> list[dict]:
    """A team's suite names failing zones or modules, or else failing test files (vitest's summary); a pass also clears
    its open test names."""
    suite = {"name": "suite", "result": res["result"], "seconds": res.get("seconds")}
    if res["result"] == "pass":
        return [suite, *({"name": name, "result": "pass", "seconds": None} for name in open_names)]
    failed = re.findall(r"(?:^|[|\n])\s*FAILED (?:ZONES|MODULES):([^|\n]*)", res.get("tail", ""))
    if res["result"] in ("fail", "hung") and failed:
        names = list(dict.fromkeys(failed[-1].split()))
        tests = [{"name": name, "result": "fail", "seconds": None} for name in names]
        tests.extend({"name": name, "result": "pass", "seconds": None} for name in open_names if name not in names)
        if res["result"] == "hung":
            tests.append(suite)
        return tests
    return file_test_rows(res, open_names) or [suite]


def validation_zone(team: Team, name: str) -> str:
    """The zone a failing validation test's finding goes to: a name that is a zone; X for `tests X (Y)`; the
    orchestrator for the suite; else the zone the [land] test_owners map names (mapped_test_owner); else the zone
    owning the test's path (path_owner), the orchestrator on a tie or when no zone owns it. A name is also read as a
    dotted Python module name (pkg.mod.test_x as pkg/mod/test_x.py) only when is_module_name says it is one (every
    dot-separated part a Python identifier, the last not a file extension); the most specific entry holding either
    form decides. Any other name (a path, check.test.ts) is read as given (Orc ruling #6998)."""
    if name in team.zones:
        return name
    if match := re.fullmatch(r"tests (.+) \(.+\)", name):
        return match[1]
    if name == "suite" or name == team.c("validation_tests", "tests/validation") or name.startswith("validation tests ("):
        return "orc"
    if zone := mapped_test_owner(team, name):
        return zone
    paths = (name, name.replace(".", "/") + ".py") if is_module_name(name) else (name,)
    return path_owner(team, *paths) or "orc"


def open_validation_finding(team: Team, C: str, test: dict, when: str, blame: dict | None = None) -> None:
    """Allocate and route one failure while the caller holds FindingsLock. Under [land] v55 a failure at a published
    commit goes to the zone whose squash made it (§10); otherwise to the zone the test belongs to (validation_zone:
    the test owner map's zone, else the zone owning its path, the orchestrator on a tie). A bisect's blame
    (bisect_blame) overrides both: the finding goes to the blamed zone, its `what` ends with the bisect's note and it
    keeps the bisect. The REQUEST asks for the fix in the zone's next squash (squash --fixes) under [land] v55, and
    for a work order landed with land --fixes otherwise."""
    items = load_findings(team, "validation")
    fid = f"validation#{len(items) + 1}"
    zone = (team.v55 and published_zone(team, C)) or validation_zone(team, test["name"])
    what = f"{test['name']} {'hangs' if test['result'] == 'hung' else 'fails'} in validation at C {C[:10]}"
    if test.get("failing"):
        what += f"; failing tests: {', '.join(test['failing'])}"
    if test.get("log"):
        what += f"; log: {test['log']}"
    items.append({"id": fid, "time": when, "by": "validation", "also": [], "feature": "validation", "wos": [],
                  "zone": zone, "where": test["name"], "severity": 2, "kind": "test", "what": what,
                  "belongs": "", "state": "open", "fixed_by": None, "closed": None, "reason": None,
                  "test": test["name"], "commits": [C]})
    if blame:
        zone, what = blame["zone"], what + blame["note"]
        items[-1].update(zone=zone, what=what, bisect=blame["bisect"])
    save_findings(team, "validation", items)
    team.notify(team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}", "REQUEST",
                f"FIX-FORWARD {fid} | zone {zone} | test {test['name']} | C {C[:10]} | {what}. "
                + (f"Route as a request for a lead; the fix goes up in the zone's next squash: codeteam-land "
                   f"{team.manifest} squash {zone} --fixes {fid}." if team.v55 else
                   f"Route as a work order; it lands with codeteam-land {team.manifest} land <wo> --fixes {fid}.")
                + landing_fix_note(team, C))


def apply_validation_findings(team: Team, C: str, tests: list[dict], when: str, blame: dict | None = None) -> None:
    """Open, extend and close validation findings from C's tests; blame routes the new ones (bisect_blame)."""
    with FindingsLock(team):
        changes = recheck_findings(tests, [fix for fix in all_findings(team)
                                          if fix["state"] == "open" and fix.get("by") == "validation"])
        for name in changes["open"]:
            open_validation_finding(team, C, next(test for test in tests if test["name"] == name), when, blame)
        for fid in changes["add"]:
            feature = fid.rsplit("#", 1)[0]
            items = load_findings(team, feature)
            commits = next(item for item in items if item["id"] == fid)["commits"]
            if C not in commits:
                commits.append(C)
                save_findings(team, feature, items)
    # update_finding acquires its own lock. Record C so Stage 7 can recognize
    # that this passing run closes the finding on C itself.
    for fid in changes["close"]:
        update_finding(team, fid, state="closed", closed=when, fixed_by=None, closed_at=C,
                       reason=f"passes in validation at C {C[:10]}")


# Above aimodel's 35 GiB replay stop, with room for one validation build's growth.
DISK_FLOOR_GIB = 60


def df_free_gib(text: str) -> float | None:
    for line in text.splitlines()[1:]:
        columns = line.split()
        if len(columns) >= 6:
            try:
                return int(columns[3]) / (1024 * 1024)
            except ValueError:
                return None
    return None


def floor_clean_command(path: str, keep: list[str]) -> str:
    # A negated ignore rule makes a kept folder not-ignored, so -X leaves it. An exclude pathspec (":!path") does not:
    # git clean -d removes an ignored folder whole (moot, #3880, 2026-11-11: the neural-embed weights went).
    keeps = " ".join(f"-e {shlex.quote('!/' + entry.strip('/'))}" for entry in [".codegraph", *keep])
    return f"cd {clone_shell_path(path)} && git clean -q -f -d -X {keeps} -- ."


def disk_check(team: Team, a: dict) -> dict:
    df = ssh(a, f"df -Pk {clone_shell_path(a['path'])}")
    free = df_free_gib(df.stdout)
    if df.returncode or free is None:
        return {"error": df.stderr.strip() or "unreadable df output"}
    floor = a.get("disk_floor_gib", DISK_FLOOR_GIB)
    disk = {"free_gib": free, "floor_gib": floor, "cleaned": False}
    if free >= floor:
        return disk
    clean = ssh(a, floor_clean_command(a["path"], a.get("keep", [])))
    if clean.returncode:
        return disk | {"error": clean.stderr.strip() or "disk-floor clean failed"}
    disk["cleaned"] = True
    df = ssh(a, f"df -Pk {clone_shell_path(a['path'])}")
    after = df_free_gib(df.stdout)
    if df.returncode or after is None:
        return disk | {"error": df.stderr.strip() or "unreadable df output after cleaning"}
    return disk | {"free_after_gib": after}


def remote_failure_lines(a: dict, C: str) -> str:
    """The failure lines of the validation machine's whole log for C, chosen there by grep with FAILURE_LINES: the
    result keeps only the log's tail, which may hold none of them (moot, 2026-11-11: two Rust failures were recorded
    as 'suite'). A local run reads its own log through failure_lines."""
    try:
        r = ssh(a, f"grep -hE {shlex.quote(FAILURE_LINES)} ~/land-check-logs/{C}.log 2>/dev/null | tail -400",
                timeout=120)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout if r.returncode in (0, 1) else ""


def kept_failure_lines(a: dict, C: str) -> str:
    """The failure lines of the kept log of tier a's run at C: read here for a local tier, on the validation machine
    for a remote one; "" when the log is missing."""
    if not a.get("local"):
        return remote_failure_lines(a, C)
    log = Path.home() / "land-check-logs" / f"{C}.log"
    return failure_lines(log.read_text(errors="replace")) if log.exists() else ""


def mark_failed_rows(tests: list[dict], failing: list[str], log: str) -> None:
    """Every fail or hung row names the kept log, and the run's failing tests when it names none of its own."""
    for test in tests:
        if test["result"] in ("fail", "hung"):
            test["log"] = log
            if failing:
                test.setdefault("failing", failing)


def validation_test_rows(team: Team, a: dict, C: str, res: dict) -> list[dict]:
    if res["result"] not in ("pass", "fail", "hung"):
        return []
    steps_log = None
    if a.get("local") and a.get("steps"):
        log = Path.home() / "land-check-logs" / f"{C}.log"
        steps_log = log.read_text() if log.exists() else ""
    failing = []
    if steps_log is None and res["result"] in ("fail", "hung"):
        lines = kept_failure_lines(a, C)
        res = dict(res, tail=res.get("tail", "") + "\n" + lines)
        failing = failing_test_names(lines)[:20]
    tests = validation_tests(res, steps_log,
                             list(dict.fromkeys(fix["test"] for fix in all_findings(team)
                                                if fix["state"] == "open" and fix.get("by") == "validation")))
    mark_failed_rows(tests, failing, validation_log(a, C))
    return tests


def validate_one(team: Team, a: dict, C: str) -> dict:
    res = check_at(team, a, C, "validation", disk_check if not a.get("local") else None)
    if not a.get("local") and int(a.get("slow_ms", 0)) and res["result"] in ("pass", "fail"):
        try:
            slow_report(team, a, C)
        except Exception as ex:  # A survey must not lose the validation result.
            res["slow_report_error"] = f"{type(ex).__name__}: {ex}"
    tests = validation_test_rows(team, a, C, res)
    row = {"time": res["time"], "commit": C, "result": res["result"], "seconds": res.get("seconds"), "tests": tests}
    row.update({key: res[key] for key in ("detail", "disk", "slow_report_error") if key in res})
    if not team.lab:
        row["v54"] = True
    with (team.dir / "validation-results.jsonl").open("a") as file:
        file.write(json.dumps(row) + "\n")
    if res["result"] in ("error", "toolchain"):
        msg = f"validation could not run on {C[:10]}: {res.get('detail', res['result'])}"
        team.notify(team.c("orchestrator", "orc"), "NOTE", msg)
        tell_bob(team, f"codeteam {team.manifest.stem}: validation check not run", msg)
    else:
        apply_validation_findings(team, C, tests, row["time"], blame=bisect_blame(team, a, row))
    return row


def promote_validated(team: Team, C: str, row: dict) -> None:
    """Stage 7 on a passing validation; never under [land] v55, where the base moves at publish (G8)."""
    if team.v55 or not stage6_passed([row], C):
        return
    try:
        stage7(team, C)
    except PromotionRefused as ex:
        print(f"Stage 7 refused at {C[:10]}: {ex}", file=sys.stderr)


def run_validation_tick(team: Team, tier: dict, C: str) -> tuple[dict | None, tuple | None]:
    with (stage_admit("Stage 6", f"validation at {C[:10]}") if tier.get("local") else nullcontext()):
        job = (time.time(), lambda: f"Stage 6 validation at {C[:10]}")
        row = validate_one(team, tier, C)
    # A promotion's docs stamp may need Stage 2 admission, so release Stage 6 first.
    promote_validated(team, C, row)
    return row, job


_RESERVATION_SAID: set[tuple] = set()


def host_reserved(host: str, C: str) -> dict | None:
    """The live reservation of Stage 6's host (D510), said once per reservation and commit in the runner's log."""
    held = HostReservation(HERE.parent / "run").held(host, time.time())
    if held and (key := (host, held.get("by"), held.get("since"), C)) not in _RESERVATION_SAID:
        _RESERVATION_SAID.add(key)
        until = time.strftime("%H:%M", time.localtime(float(held["until"])))
        print(f"Stage 6 at {C[:10]} waits: {host} is reserved by {held.get('by')} until {until} ({held.get('reason')})",
              flush=True)
    return held


def cmd_host_reserve(team: Team, a) -> None:
    """Reserve a validation host for this team's timed run (D510): no team starts a new Stage 6 run there until it
    is released or its minutes run out (at most HostReservation's cap); a run already going finishes."""
    try:
        row = HostReservation(HERE.parent / "run").take(a.host, a.minutes, team.manifest.stem, a.reason, time.time())
    except ValueError as ex:
        die(f"host-reserve: {ex}")
    print(f"{a.host} reserved by {row['by']} until {time.strftime('%H:%M', time.localtime(row['until']))}")


def cmd_host_release(team: Team, a) -> None:
    try:
        released = HostReservation(HERE.parent / "run").release(a.host, team.manifest.stem, time.time())
    except ValueError as ex:
        die(f"host-release: {ex}")
    if not released:
        die(f"host-release: {a.host} is reserved by another team, not {team.manifest.stem}")
    print(f"{a.host} released")


def due_validation(team: Team) -> tuple[dict, str] | None:
    """The tier and commit to validate now, or None. The v5.4 move (runner_unmoved, move_tip) does not hold a
    [land] v55 team, whose target is the base's tip."""
    if halted(team) or (not team.v55 and runner_unmoved(team, "validate-run")):
        return None
    C = stage6_target(team)
    tier = alpha_cfg(team)
    rows = stage_rows(team, validation_rows(team), None if team.v55 else move_tip(team))
    if tier and validate_due(rows, C, time.time(), float(team.c("validate_retry_min", 60)) * 60):
        if not tier.get("local") and tier.get("host") and host_reserved(tier["host"], C):
            return None
        return tier, C
    return None


def cmd_validate_run(team: Team, a) -> dict | None:
    line_buffered_stdout()
    with (team.dir / "validate-run.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("a validation runner is already running")
            return None
        while True:
            drive_buildq_restart(team)
            if runner_restart(team, "validate-run"):
                return None
            row = None
            job = None
            due = due_validation(team)
            if due is not None:
                if runner_restart(team, "validate-run"):
                    return None
                row, job = run_validation_tick(team, *due)
            if runner_restart(team, "validate-run", job):
                return row
            if a.once:
                return row
            time.sleep(float(team.c("validate_poll_s", 60)))


def results(team):
    p = team.dir / "results.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def stage6_passed(rows: list[dict], C: str) -> bool:
    row = next((row for row in reversed(rows) if row["commit"] == C), None)
    return row is not None and row["result"] == "pass" and all(test["result"] == "pass" for test in row["tests"])


def landed_hashes(team: Team) -> dict[str, str]:
    """Map every member of a landed set to its landing commit."""
    path = team.dir / "landed.log"
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []
    return {wo: row["hash"] for row in rows if row.get("hash") for wo in row["wos"]}


def landings(team: Team) -> list[tuple[str, str, str | None]]:
    """Landed work orders in landing order: [(hash, wo, zone)]."""
    p = team.dir / "landed.log"
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []
    return [(row["hash"], row["wos"][0], row.get("zone")) for row in rows if row.get("hash")]


def bisect_landing(team: Team, a: dict, hashes: list[str], good: set[str], bad: str) -> int:
    if bad not in hashes:
        die(f"{bad} is not a landing")
    hi = hashes.index(bad)
    lo = max((i for i, h in enumerate(hashes[:hi]) if h in good), default=-1)
    cand = list(range(lo + 1, hi + 1))  # The culprit is after the last pass and at or before bad.
    while len(cand) > 1:
        mid = cand[len(cand) // 2 - 1]
        res = check_at(team, a, hashes[mid], "validation")
        if res["result"] == "pass":
            cand = [i for i in cand if i > mid]
        elif res["result"] == "fail":
            cand = [i for i in cand if i <= mid]
        else:
            die(f"bisect stopped: {res.get('detail')}", 1)
    return cand[0]


def cmd_alpha_bisect(team: Team, args) -> None:
    """Probe validation without recording Stage 6 runs; report the first bad landing after confirming it.

    A bisect is run by hand and reverts nothing (SPEC-branch-flow-v5.1, alpha-bisect and revert)."""
    a = alpha_cfg(team) or die("no alphallm")
    seq = landings(team)
    hashes = [h for h, _, _ in seq]
    rows = validation_rows(team)
    good = {row["commit"] for row in rows if stage6_passed(rows, row["commit"])}
    index = bisect_landing(team, a, hashes, good, args.hash)
    h, wo, zone = seq[index]
    parent = hashes[index - 1] if index > 0 else out(team.repo, "rev-parse", f"{h}^")
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    files = out(team.repo, "diff", "--name-only", f"{h}^", h).split()
    orc = team.c("orchestrator", "orc")
    if files and all(f.endswith(docs) for f in files):
        team.notify(orc, "NOTE", f"validation bisect stopped at {wo} ({h[:10]}), a docs-only landing: not blamed and "
                                 "not reverted. The failure is older or flaky; the next landing's run tells.")
        return
    again = check_at(team, a, h, "validation")
    if again["result"] == "pass":
        team.notify(orc, "NOTE", f"validation bisect: {wo} ({h[:10]}) passed when run again: flaky, not reverted.")
        return
    if parent not in good:
        before = check_at(team, a, parent, "validation")
        if before["result"] != "pass":
            team.notify(orc, "NOTE", f"validation bisect: {h[:10]}'s parent {parent[:10]} fails too: the failure is "
                                     f"older than {wo}, which is not reverted.")
            return
    team.notify(orc, "NOTE", f"validation bisect: {wo} (landed at {h[:10]}, zone {zone}) broke the validation suite.")
    team.notify(f"Coord-{zone}", "NOTE", f"validation bisect: {wo} (landed at {h[:10]}) broke landing's "
                                         "validation suite.")
    print(f"culprit: {wo} at {h[:10]} (zone {zone})")


class PromotionRefused(Exception):
    """A Stage 7 refusal reason for the runner to log or the CLI to report."""


def closing_commit(finding: dict, landed: dict[str, str]) -> str | None:
    # A named fix must resolve to its landing; a missing landing is not proof of closure in C.
    if finding.get("fixed_by"):
        return landed.get(finding["fixed_by"])
    if finding.get("closed_at"):
        return finding["closed_at"]
    if match := re.match(r"passes (?:in validation at C|at M) ([0-9a-fA-F]+)\b", finding.get("reason") or ""):
        return match[1]
    return None


def ancestry(team: Team) -> Callable[[str, str], bool]:
    # Cache repeated comparisons within this gate; an indeterminate git result must not admit a candidate.
    @cache
    def is_ancestor(a: str, b: str) -> bool:
        result = git(team.repo, "merge-base", "--is-ancestor", a, b, check=False)
        if result.returncode not in (0, 1):
            raise PromotionRefused(f"cannot determine git ancestry of {a} and {b} (exit {result.returncode})")
        return result.returncode == 0

    return is_ancestor


def promotion_stamp(team: Team, h: str, base: str) -> None:
    """Queue a later stamp; a stamp failure is reported without holding the proven promotion."""
    try:
        stamp = stamp_docs(team, h, base)
    except (SystemExit, Exception) as ex:
        why = str(ex) if isinstance(ex, StampFailed) else f"{type(ex).__name__}: {ex} (the reason is in validate-run.log)"
        message = f"Document stamp failed for {h}: {why}\nPromoted without a stamp; its documents stay owed to the next one."
        print(message, file=sys.stderr)
        team.notify(team.c("orchestrator", "orc"), "NOTE", " | ".join(x.strip() for x in message.splitlines() if x.strip()))
        return
    if stamp:
        print(f"Document stamp {stamp} queued for landing; it reaches base with a later promotion.", file=sys.stderr)


def stage7(team: Team, C: str) -> str:
    """Persist promotion intent before moving refs; replay all effects before deleting that intent."""
    with Lock(team):
        path = team.dir / "promote.json"
        if path.exists():
            record = json.loads(path.read_text())
        else:
            check_promotion(team, C)
            old_integration = out(team.repo, "rev-parse", team.integration)
            current_base = out(team.repo, "rev-parse", team.m.get("base", "main"))
            if current_base == old_integration and (C == current_base or ancestry(team)(C, current_base)):
                return current_base
            record = {"C": C, "old_integration": old_integration, "time": now()}
            save_record(path, record)
        finish_promotion(team, record)
        path.unlink()
        return record["C"]


def check_promotion(team: Team, C: str) -> None:
    T = move_tip(team)
    if T is not None and C != T and not ancestry(team)(T, C):
        raise PromotionRefused(f"{C} is before the v5.4 move-over tip {T}")
    if C in set_inner_commits(team):
        raise PromotionRefused(f"{C[:10]} is inside a --with set's landing; only the set's last commit holds all of it")
    if not stage6_passed(stage_rows(team, validation_rows(team), T), C):
        raise PromotionRefused(f"{C} has no passing Stage 6 validation; every test must pass")
    if blocked := unfixed_failures(C, all_findings(team), landed_hashes(team), ancestry(team)):
        raise PromotionRefused(f"{C} has test failures not fixed at or before it: {', '.join(blocked)}")
    if not ancestry(team)(C, team.landing):
        raise PromotionRefused(f"{C[:10]} is not on {team.landing}")
    if not team.lab and (holders := integration_holders(team)):
        raise PromotionRefused("landing or integration is checked out in " + ", ".join(holders))
    if out(team.repo, "rev-parse", "--abbrev-ref", "HEAD") != team.m.get("base", "main"):
        raise PromotionRefused(f"the base checkout {team.repo} is not on {team.m.get('base', 'main')}")


def finish_promotion(team: Team, record: dict) -> None:
    C, old = record["C"], record["old_integration"]
    base = team.m.get("base", "main")
    if out(team.repo, "rev-parse", "--abbrev-ref", "HEAD") != base:
        raise PromotionRefused(f"the base checkout {team.repo} is not on {base}")
    if not ancestry(team)(C, base):
        result = git(team.repo, "merge", "--ff-only", "-q", C, check=False,
                     env=dict(os.environ, **{LAND_TOOL_ENV: "1"}))
        if result.returncode:
            raise PromotionRefused(f"the base checkout {team.repo} could not move to {C[:10]}: "
                                   f"{(result.stderr or result.stdout).strip()[-400:]}")
        record_positions(team, {f"refs/heads/{base}": C}, "promote")
    sync_integration(team)
    team.log({"time": now(), "promote": C, "to": base})
    promoted_notices(team, old, C)
    after_promote(team, old, C)
    promotion_stamp(team, C, old)
    print(f"promoted {C[:10]} to {base}")


def sync_integration(team: Team) -> bool:
    base = out(team.repo, "rev-parse", team.m.get("base", "main"))
    old = out(team.repo, "rev-parse", team.integration)
    if old == base:
        return False
    if not team.lab and (holders := integration_holders(team)):
        raise PromotionRefused("landing or integration is checked out in " + ", ".join(holders))
    if not ancestry(team)(old, base):
        raise PromotionRefused(f"{team.integration} is not an ancestor of base; refusing to overwrite it")
    result = git(team.repo, "update-ref", f"refs/heads/{team.integration}", base, old, check=False,
                 env=dict(os.environ, **{LAND_TOOL_ENV: "1"}))
    if result.returncode:
        raise PromotionRefused(f"could not sync {team.integration} to base: {result.stderr.strip()}")
    record_positions(team, {f"refs/heads/{team.integration}": base}, "sync-integration")
    return True


def unfixed_failures(C: str, findings: Iterable[dict], landed: dict[str, str],
                     is_ancestor: Callable[[str, str], bool]) -> list[str]:
    blocked = []
    for finding in findings:
        if "test" not in finding:
            continue
        if finding["state"] == "dropped":
            continue                    # Bob, 2026-11-11 (Q-49): a dropped finding holds nothing; its reason stays on record
        if not any(commit == C or is_ancestor(commit, C) for commit in finding.get("Ms", []) + finding.get("commits", [])):
            continue
        closing = closing_commit(finding, landed)
        if finding["state"] != "closed" or closing is None or not (closing == C or is_ancestor(closing, C)):
            blocked.append(finding["id"])
    return blocked


def promotion_target(team: Team) -> str | None:
    T = move_tip(team)
    rows = stage_rows(team, validation_rows(team), T)
    is_ancestor = ancestry(team)
    findings, landed, inner = list(all_findings(team)), landed_hashes(team), set_inner_commits(team)
    return next((row["commit"] for row in reversed(rows)
                 if row["commit"] not in inner and (T is None or row["commit"] == T or is_ancestor(T, row["commit"]))
                 and stage6_passed(rows, row["commit"]) and is_ancestor(row["commit"], team.landing)
                 and not unfixed_failures(row["commit"], findings, landed, is_ancestor)), None)


_stage_sequence = count()


def buildq_dir() -> Path:
    return Path(os.environ.get("CODETEAM_QUEUE_DIR") or HERE.parent / "run" / "queue")


@contextmanager
def restart_lock(qdir: Path) -> Iterator[Path]:
    rdir = qdir.parent / "restart"
    rdir.mkdir(parents=True, exist_ok=True)
    with (rdir / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield rdir


@contextmanager
def stage_admit(stage: str, name: str, qdir: Path | None = None,
                holds: tuple[str, list[str]] | None = None) -> Iterator[None]:
    """Admit a stage run, recording it in restart/stages/ for as long as it runs; a pending build-queue restart does
    not hold it (D584). Under the lock it first removes the records of processes that are no longer alive.
    holds=(team key, work orders): the run works in those work orders' trees and records, so it is refused while a
    live run of the same team holds any of them (Orc-Tessera #4090, D394: a second land of a work order mid Stage 2
    read the set's merge in its tree and was refused for another member's files)."""
    with restart_lock(qdir if qdir is not None else buildq_dir()) as rdir:
        stages = rdir / "stages"
        stages.mkdir(exist_ok=True)
        remove_dead_stages(stages)
        row = {"stage": stage, "name": name, "pid": os.getpid(), "started": now()}
        if holds:
            for other in stage_holders(rdir, *holds):
                wo = next(w for w in holds[1] if w in other["wos"])
                die(f"{wo}: a land of it is already running (pid {other['pid']}, {other['stage']} {other['name']}, "
                    f"since {other['started']}). Its tree stays on that run's merge until it ends: wait for its result, "
                    f"or stop it with `kill -TERM {other['pid']}` (never -9), which puts the tree back on its branch.")
            row.update(team=holds[0], wos=list(holds[1]))
        path = stages / f"{os.getpid()}-{next(_stage_sequence)}.json"
        path.write_text(json.dumps(row) + "\n")
    # Admission protects the whole run; the flock protects only its check-and-write.
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def stage_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stage_wos(row: dict) -> list[str]:
    """The work orders a stage record holds: its wos, or, for a land recorded before D394 (no team, no wos), the names
    in its Stage 2 name "check of a, b" (D401: the next land puts a set merge back, so such a land must hold too)."""
    if "wos" in row:
        return row["wos"]
    name = row.get("name", "")
    return name.removeprefix("check of ").split(", ") if row.get("stage") == "Stage 2" and name.startswith("check of ") \
        else []


def stage_holders(rdir: Path, team_key: str, wos: list[str], alive: Callable[[int], bool] = stage_alive) -> list[dict]:
    """The live admissions of other processes for team_key that hold any of wos; a dead one is skipped here and
    removed at admission (stage_admit). A record from before D394 has no team and counts for every team."""
    held = []
    for path in sorted((rdir / "stages").glob("*.json")):
        try:
            row = json.loads(path.read_text())
        except FileNotFoundError:
            continue                    # A stage may finish during the scan.
        if (row.get("team", team_key) == team_key and row["pid"] != os.getpid() and set(stage_wos(row)) & set(wos)
                and alive(row["pid"])):
            held.append(row)
    return held


def remove_dead_stages(stages: Path) -> None:
    for path in stages.glob("*.json"):
        try:
            row = json.loads(path.read_text())
        except FileNotFoundError:
            continue                    # A stage may finish during the scan.
        if not stage_alive(row["pid"]):
            path.unlink(missing_ok=True)


def save_buildq_restart(rdir: Path, request: dict) -> None:
    temporary = rdir / "buildq.tmp"
    temporary.write_text(json.dumps(request) + "\n")
    temporary.replace(rdir / "buildq.json")


def request_buildq_restart(qdir: Path, tip: str, files: list[str]) -> None:
    with restart_lock(qdir) as rdir:
        save_buildq_restart(rdir, {"requested": now(), "requested_ts": time.time(), "tip": tip,
                                  "files": files})


def buildq_restart_step(team: Team, qdir: Path | None = None, kickstart: Callable | None = None) -> bool:
    """Restart the build queue at once if a restart is requested: its runner adopts running jobs, so nothing waits
    (D584). One NOTE to the orchestrator says how it went; the request is removed either way."""
    qdir = qdir if qdir is not None else buildq_dir()
    if not (qdir.parent / "restart" / "buildq.json").exists():
        return False
    with restart_lock(qdir) as rdir:
        path = rdir / "buildq.json"
        if not path.exists():
            return False
        request = json.loads(path.read_text())
        try:
            if kickstart is None:
                subprocess.run(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/com.bob.codeteam-buildq"], check=True)
            else:
                kickstart()
        except (OSError, subprocess.CalledProcessError) as ex:
            msg = f"Could not restart com.bob.codeteam-buildq at {request['tip'][:10]}: {ex}; restart it by hand"
        else:
            msg = f"Restarted com.bob.codeteam-buildq for {team.m.get('base', 'main')} {request['tip'][:10]}"
        try:
            team.notify(team.c("orchestrator", "orc"), "NOTE", msg)
        finally:
            path.unlink()
        return True


def drive_buildq_restart(team: Team) -> None:
    if not own_checkout(team):
        return
    try:
        buildq_restart_step(team)
    except Exception as ex:
        print(f"buildq_restart_step: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)


def restart_targets(files: Iterable[str], root: Path = HERE.parent) -> dict[str, bool]:
    """What a promote that changed files must restart. The runners and the build queue restart when their program or a
    share/ module it imports changed, as root's own import lines say (D558: the hand-kept lists missed codeteam_tm,
    D552's codeteam_finding_holds and D555's build-queue modules). Import lines miss what is loaded by path, so those
    files are matched by prefix: bin/land_v55/ and share/codeteam_jj_* for the runners, bin/buildq/ for the queue,
    share/codeteam_launchd_* for the loops."""
    files = set(files)
    # bin/codeteam binds bin/land_v55/session/ at import, and the v2 loops load bin/codeteam. Once the shared lane's
    # split lands, share/codeteam_launchd.py is a facade over share/codeteam_launchd_* pieces, so a change to one piece
    # restarts the loops too; until then the prefix matches no file.
    return {"loops": bool(files & {"bin/codeteam", "share/codeteam_launchd.py",
                                   "share/codeteam_detached_wo_branches.py"}) or
                     any(path.startswith(("v2/codeteam2/", "v2/bin/", "bin/land_v55/session/",
                                          "share/codeteam_launchd_")) for path in files),
            # bin/land_v55/ is loaded with importlib, and share/codeteam_jj.py loads its codeteam_jj_* pieces by path,
            # not by import lines, so program_modules cannot see either.
            "runners": bool(files & codeteam_program_modules.program_modules(root, "bin/codeteam-land")) or
                       any(path.startswith(("bin/land_v55/", "share/codeteam_jj_")) for path in files),
            # bin/buildq/ holds bin/codeteam-buildq's package once the build queue's split lands; matched by prefix, as
            # bin/land_v55/ is above, since program_modules reads import lines only.
            "buildq": bool(files & codeteam_program_modules.program_modules(root, "bin/codeteam-buildq")) or
                      any(path.startswith("bin/buildq/") for path in files)}


def own_checkout(team: Team) -> bool:
    return team.repo.resolve() == HERE.parent.resolve()


def loop_processes(program: Path) -> dict[Path, list[int]]:
    """Group the process IDs of the codeteam2 run loops whose program is `program` by resolved manifest path; session
    processes, shell parents and loops of another checkout's codeteam2 do not match."""
    processes = {}
    pattern = re.compile(r"\s*(\d+)\s+(?:(?:\S*/)?[Pp]ython[\d.]*(?:\s+-\S+)*\s+)?"
                         r"((?:\S*/)?codeteam2)\s+run\s+(.+?)\s*")
    program = program.resolve()
    listing = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True, check=True)
    for line in listing.stdout.splitlines():
        if (match := pattern.fullmatch(line)) and Path(match[2]).expanduser().resolve() == program:
            manifest = Path(match[3]).expanduser().resolve()
            processes.setdefault(manifest, []).append(int(match[1]))
    return processes


def wait_loop_exit(target: Team) -> bool:
    lock_path = (target.root if "worktree_root" in target.m else
                 Path.home() / "devlop" / f"{target.m['product']}-team") / "team" / "v2" / "run.lock"
    if not lock_path.exists():
        return True
    # Promotion has already moved the base; a stuck loop must not hold up all other restarts.
    deadline = time.monotonic() + 30
    with lock_path.open("a") as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(lock, fcntl.LOCK_UN)
                return True
            except BlockingIOError:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                time.sleep(min(0.1, remaining))


def restart_loops(teams: list[Team], tip: str, processes: dict[Path, list[int]], program: Path) -> None:
    """Stop each team's loops in processes and start the team's loop again with program's ensure-loop."""
    for target in teams:
        pids = processes.get(target.manifest, [])
        if not pids:
            continue
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if not wait_loop_exit(target):
            msg = f"Could not restart codeteam2 loop for {target.manifest.stem} at {tip[:10]}: run.lock still held after 30 s."
            print(msg, file=sys.stderr)
            target.notify(target.c("orchestrator", "orc"), "NOTE", msg)
            continue
        try:
            subprocess.run([str(program), "ensure-loop", str(target.manifest)], check=True)
        except (subprocess.CalledProcessError, OSError) as ex:
            msg = f"Could not restart codeteam2 loop for {target.manifest.stem} at {tip[:10]}: ensure-loop failed: {ex}"
            print(msg, file=sys.stderr)
            target.notify(target.c("orchestrator", "orc"), "NOTE", msg)
            continue
        target.notify(target.c("orchestrator", "orc"), "NOTE",
                      f"Restarted codeteam2 loop for {target.manifest.stem} at {tip[:10]}; no session ended.")


def promote_note(team: Team, msg: str) -> None:
    """A failure after the base has moved: on stderr (the runner's log) and as a NOTE to team's orchestrator."""
    print(msg, file=sys.stderr)
    team.notify(team.c("orchestrator", "orc"), "NOTE", msg)


def manifest_team(team: Team, manifest: Path, tip: str) -> Team | None:
    """The Team of a manifest a runner job or a loop names, wherever it lives; None after a promote_note when it cannot
    be read, since the base has already moved."""
    try:
        return Team(manifest, create=False)
    except (OSError, ValueError, KeyError) as ex:
        promote_note(team, f"{manifest} not restarted at {tip[:10]}: its manifest cannot be read: "
                           f"{type(ex).__name__}: {ex}")
        return None


def request_runner_restarts(team: Team, tip: str) -> None:
    """Ask every runner whose launchd program is team.repo's codeteam-land to restart at tip, wherever its manifest
    lives (codeteam_runner_jobs, D544); each restarts itself between jobs (runner_restart)."""
    request = {"requested": now(), "requested_ts": time.time(), "tip": tip}
    for manifest, command in codeteam_runner_jobs.runner_jobs(team.repo, plist_path(team).parent):
        target = manifest_team(team, manifest, tip)
        if target is None:
            continue
        directory = target.dir / "restart"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{command}.json"
        # Readers see a whole request even when they finish a job during this write.
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(request) + "\n")
        temporary.replace(path)


def restart_repo_loops(team: Team, tip: str) -> None:
    """Restart every codeteam2 loop that runs team.repo's codeteam2, wherever its manifest lives (D544). The base has
    already moved: a failed process listing is a NOTE, never raised past the promote."""
    program = team.repo / "v2" / "bin" / "codeteam2"
    try:
        processes = loop_processes(program)
    except (subprocess.CalledProcessError, OSError) as ex:
        promote_note(team, f"codeteam2 loops not restarted at {tip[:10]}: listing the processes with ps failed: {ex}")
        return
    if not processes:
        # None found could mean the listing missed running loops; ask for a manual check.
        promote_note(team, f"codeteam2 loops not restarted at {tip[:10]}: ps listed no codeteam2 run loop of "
                           f"{program}; check the loops and restart them by hand")
        return
    teams = [target for target in (manifest_team(team, manifest, tip) for manifest in sorted(processes)) if target]
    restart_loops(teams, tip, processes, program)


def refresh_team_lanes(team: Team, files: list[str], tip: str) -> None:
    """A changed manifest in this checkout's teams/ refreshes its team's team.json lanes, which the zone guard reads
    (Q-live-walls, D492). The base has moved, so each failure, an import one too, is a NOTE."""
    try:
        import codeteam_refresh_lanes
        messages = codeteam_refresh_lanes.refresh_lanes(team.repo, files, sorted((HERE.parent / "teams").glob("*.toml")),
                                                        HERE / "codeteam")
    except Exception as ex:
        messages = [f"team.json lanes not refreshed at {tip[:10]}: {type(ex).__name__}: {ex}"]
    for msg in messages:
        promote_note(team, msg)


def after_promote(team: Team, old: str, new: str) -> None:
    """Restart what runs the programs a promote changed. Only a checkout of codeteam's tools has any: this one, or a
    fork whose runners and loops other teams run (codeteam-jj's: D413, Orc-Codeteam-jj #4589, D544), so a product's
    promote does nothing here. The runners and loops are found by the program they run, wherever their manifests
    live. Lanes and the build queue are this checkout's own: a fork's promote leaves them to the fork."""
    if not (team.repo / "bin" / "codeteam-land").is_file():
        return
    files = out(team.repo, "diff", "--name-only", old, new).splitlines()
    if own_checkout(team):
        refresh_team_lanes(team, files, new)
    targets = restart_targets(files, team.repo)
    if targets["runners"]:
        request_runner_restarts(team, new)
    if targets["loops"]:
        restart_repo_loops(team, new)
    if targets["buildq"] and own_checkout(team):
        runs = codeteam_program_modules.program_modules(team.repo, "bin/codeteam-buildq")
        request_buildq_restart(buildq_dir(), new,
                               [path for path in files if path in runs or path.startswith("bin/buildq/")])


def runner_restart(team: Team, command: str, job: tuple[float, Callable[[], str]] | None = None) -> bool:
    """At a whole-stage boundary, consume a request and let launchd's KeepAlive load the new program. The line goes to
    the runner's own log (<land>/<command>.log), not to the orchestrator: a routine restart asks nothing of it, and
    the watchdog reports a runner that does not come back (Orc-Mortar #4097, D398: three NOTEs to every team for each
    move of codeteam's main, labelled with the team's base as if its own main had moved)."""
    path = team.dir / "restart" / f"{command}.json"
    if not path.exists():
        return False
    request = json.loads(path.read_text())
    waited = job[1]() if job is not None and job[0] < request["requested_ts"] else "it had no job running"
    runner = {"queue-run": "land", "recheck-run": "recheck", "validate-run": "validate"}[command]
    print(f"{now()} restarting com.bob.codeteam-{runner}.{team.manifest.stem}: codeteam's landing tool changed "
          f"(codeteam {request['tip'][:10]}); waited for: {waited}", flush=True)
    path.unlink()
    return True


def promoted_notices(team: Team, old: str, new: str) -> None:
    files = out(team.repo, "diff", "--name-only", old, new).splitlines()
    is_ancestor = ancestry(team)
    wos = [wo for row in read_landing_rows(team) if row.get("hash") and is_ancestor(row["hash"], new)
           and not is_ancestor(row["hash"], old) for wo in row.get("wos", [])]
    for to, zones in promotion_coordinators(team, files).items():
        team.notify(to, "NOTE", f"Promoted {new} ({', '.join(wos) or 'no recorded work orders'}) to base and integration; "
                    f"changes your zones: {', '.join(zones)}; merge integration at your next stopping point.")
    msg = f"{team.m.get('base', 'main')} promoted to {new[:10]} (Stage 6 passed at {new[:10]})."
    team.notify(team.c("orchestrator", "orc"), "PUSHED", msg)
    for assistant in team.m.get("assistants") or []:
        if (assistant.get("role") or assistant.get("name") or "").lower() == "backporter":
            team.notify(assistant.get("name"), "PUSHED", msg + " Ship it: your EE checks on the new tip, then push it to GitHub.")


def promotion_coordinators(team: Team, files: list[str]) -> dict[str, list[str]]:
    reached = set(reach(team, team.repo, files)) if files else set()
    if files:
        reached.add("orc")
    open_zones = {rec["zone"] for _, rec in open_records(team)}
    coordinators = {}
    for zone in sorted(open_zones & reached):
        to = team.c("orchestrator", "orc") if zone == "orc" else f"Coord-{zone}"
        coordinators.setdefault(to, []).append(zone)
    return coordinators


def cmd_promote(team: Team, args) -> str:
    """Finish an interrupted promotion, or promote the requested or newest eligible validated landing. Refused under
    [land] v55, where the base moves at publish (G8)."""
    if team.v55:
        die("promote is not used under [land] v55: the base moves at publish (G8)")
    try:
        pending = team.dir / "promote.json"
        if not pending.exists() and v54_unmoved(team):
            die(NOT_MOVED)
        C = json.loads(pending.read_text())["C"] if pending.exists() else args.hash or promotion_target(team)
        if C is None:
            raise PromotionRefused("nothing has passing Stage 6 validation with failures fixed at or before it")
        return stage7(team, C)
    except PromotionRefused as ex:
        die(str(ex))


def cmd_migrate_v54(team: Team, a) -> None:
    if team.lab:
        die("migrate-v54 is not for lab teams")
    if holders := integration_holders(team):
        die("landing or integration is checked out in " + ", ".join(holders))
    path = team.dir / "v54-move.json"
    with Lock(team):
        if path.exists():
            record = json.loads(path.read_text())
        else:
            if (team.dir / "promote.json").exists():
                die(f"finish the interrupted promotion first: codeteam-land {team.manifest} promote")
            if git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}", check=False).returncode == 0:
                die(f"{team.landing} already exists and was not created by migrate-v54")
            record = {"old_integration": out(team.repo, "rev-parse", team.integration),
                      "base": out(team.repo, "rev-parse", team.m.get("base", "main")), "started": now(), "done": []}
            save_record(path, record)
        migrate_v54_steps(team, path, record)
    print("migrate-v54 complete; recorded steps are settled")


def migrate_v54_steps(team: Team, path: Path, record: dict) -> None:
    old, base = record["old_integration"], record["base"]
    env = dict(os.environ, **{LAND_TOOL_ENV: "1"})
    landing = git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}", check=False)
    if landing.returncode:
        git(team.repo, "update-ref", f"refs/heads/{team.landing}", old, "", env=env)
    elif landing.stdout.strip() != old:
        die(f"{team.landing} moved from the recorded move-over hash {old}")
    move_done(path, record, "landing")
    cmd_install_hook(team, argparse_ns())
    move_done(path, record, "hook")
    if out(team.repo, "rev-parse", team.integration) != base:
        adopt = Path(out(team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "codeteam-adopt"
        adopt.write_text(base + "\n")
        try:
            git(team.repo, "update-ref", f"refs/heads/{team.integration}", base, old, env=env)
        finally:
            adopt.unlink(missing_ok=True)
        record_positions(team, {f"refs/heads/{team.integration}": base}, "migrate-v54")
    move_done(path, record, "integration")
    if not any(row.get("move") for row in read_recheck(team)):
        with (team.dir / "recheck.jsonl").open("a") as file:
            file.write(json.dumps(recheck_row(old, "v54-move", [], team.zones, now()) | {"move": True}) + "\n")
    move_done(path, record, "recheck")
    move_backlog(team, base, old)
    move_done(path, record, "backlog")


def move_done(path: Path, record: dict, step: str) -> None:
    if step not in record["done"]:
        record["done"].append(step)
        save_record(path, record)


def move_backlog(team: Team, base: str, old: str) -> None:
    files = out(team.repo, "diff", "--name-only", base, old).splitlines()
    pending = []
    for zone in sorted(team.zones):
        if not touches_zone(team.zones, files, zone):
            continue
        path = team.dir / "reviews" / f"backlog-{safe(zone)}.json"
        if not path.exists():
            save_record(path, {"zone": zone, "from": base, "to": old, "state": "pending", "requested": None})
        row = json.loads(path.read_text())
        if row.get("requested") is None:
            pending.append((path, row))
    if not pending:
        return
    commands = [f"zone {row['zone']}: " + shlex.join(["git", "-C", str(team.repo), "log", "--no-merges", "-p",
                f"{row['from']}..{row['to']}", "--", *team.zones[row["zone"]]]) +
                f"; codeteam-land {team.manifest} finding v54-backlog-{row['zone']} --zone {row['zone']} "
                "--where <file:line> --severity 1|2|3 --kind <kind> --what <text>; "
                f"codeteam-land {team.manifest} reviewed backlog-{row['zone']}" for _, row in pending]
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST", "v5.4 backlog review per zone: " + "; ".join(commands))
    for path, row in pending:
        row["requested"] = now()
        save_record(path, row)
