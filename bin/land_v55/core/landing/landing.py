# The landing section of bin/codeteam-land, run in its namespace by land_v55/core (to be split in land-3).
# Over 150 lines until land-3 splits it into one file per symbol: land-2 moved the section whole.
# The entry imports these too; the lines here let scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_step_timing.step_timing this file uses.
import codeteam_step_timing

# ---------------------------------------------------------------- landing

class Lock:
    """The team's landing lock, for one `with` block: the block's end unlocks and closes the file (D500)."""
    def __init__(self, team):
        self.f = open(team.dir / "lock", "w")

    def __enter__(self):
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        try:
            fcntl.flock(self.f, fcntl.LOCK_UN)
        finally:
            self.f.close()


def integration_holders(team):
    """Worktrees on landing or integration; only a lab team's base checkout may hold its single branch."""
    paths, cur = [], None
    refs = {f"branch refs/heads/{team.integration}", f"branch refs/heads/{team.landing}"}
    for line in out(team.repo, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            cur = line[9:]
        elif line in refs:
            paths.append(cur)
    return paths


def move_landing(team: Team, tip: str, old: str) -> bool:
    """Compare-and-move landing; a lab's checked-out base uses a fast-forward merge. Under [land] v55 a move that
    succeeds is recorded when landing is a guarded ref (a lab team, where it is base)."""
    env = dict(os.environ, **{LAND_TOOL_ENV: "1"})
    if team.lab and any(Path(h).resolve() == team.repo for h in integration_holders(team)):
        result = git(team.repo, "merge", "--ff-only", "-q", tip, check=False, env=env)
    else:
        result = git(team.repo, "update-ref", f"refs/heads/{team.landing}", tip, old, check=False, env=env)
    if result.returncode:
        print(f"{team.landing} did not move: {result.stderr.strip()}; the entry stays queued", file=sys.stderr)
        return False
    record_positions(team, {f"refs/heads/{team.landing}": tip}, "land")
    return True


def prepare(team, tree):
    """[land].prepare (e.g. `npm ci --prefer-offline --no-audit`): run in the tree when [land].prepare_key (a
    lockfile; default package-lock.json) changed since it last ran there (no mark yet counts as changed).
    The mark (codeteam-prepared: the key's sha256, or none when the key is absent) lives in the tree's own .jj in a
    v5.5 jj folder, since each jj workspace has its own .jj while its git dir may be absent or shared with other
    folders; else in its git dir.
    An exclusive flock on codeteam-prepare.lock beside the mark covers the check, the run and the mark write, so two
    cuts in one zone folder never run the command at once."""
    cmd = team.c("prepare", None)
    if not cmd:
        return
    key = Path(tree) / team.c("prepare_key", "package-lock.json")
    digest = hashlib.sha256(key.read_bytes()).hexdigest() if key.exists() else "none"
    jj = Path(tree) / ".jj"
    mark_dir = jj if jj.is_dir() else Path(out(tree, "rev-parse", "--path-format=absolute", "--git-dir"))
    mark = mark_dir / "codeteam-prepared"
    with open(mark_dir / "codeteam-prepare.lock", "a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        if mark.exists() and mark.read_text().strip() == digest:
            return
        r = subprocess.run(cmd, shell=True, cwd=tree, capture_output=True, text=True, env=team_env(team))
        if r.returncode:
            die(f"prepare failed in {tree}: {(r.stdout + r.stderr).strip()[-500:]}", 1)
        mark.write_text(digest + "\n")


def duplicate_rulings(tree):
    """Ruling numbers that head two entries of a RULINGS.md (R-21: the register is not union-merged, and a number is
    never used twice). An entry is a Markdown heading that starts with its number: '## R-12. ...'."""
    found = []
    for f in Path(tree).glob("**/DECISIONS.md"):       # the union-merged decision logs: '249. **...' entries (Kong F-2)
        if any(x in f.parts for x in (".git", "node_modules", "target", ".build", "_public")):
            continue
        try:
            nums = re.findall(r"^(\d+)\. \*\*", f.read_text(errors="replace"), re.M)
        except OSError:
            continue
        found += [f"{n} ({f.relative_to(tree)})" for n in sorted({n for n in nums if nums.count(n) > 1}, key=int)]
    for f in Path(tree).glob("**/RULINGS.md"):
        if any(x in f.parts for x in (".git", "node_modules", "target", ".build", "_public")):
            continue
        try:
            nums = re.findall(r"^#+\s*\**R-(\d+)\b", f.read_text(errors="replace"), re.M)
        except OSError:
            continue
        found += [f"R-{n} ({f.relative_to(tree)})" for n in sorted({n for n in nums if nums.count(n) > 1}, key=int)]
    return found


def records_pass(text):
    """True when the step's output names zone-test records and every one of them is a PASS (#1981: codegraph's gate
    marked three zones FAIL whose zone-test runs each ended PASS with a record, at load ~100)."""
    recs = re.findall(r"zone-test: (PASS|FAIL) \(exit \d+\); record (\S+\.json)", text)
    if not recs or any(r != "PASS" for r, _ in recs):
        return False
    # Nothing may have failed after the last record (Kong F-1: an `A && B` step whose B died before its record).
    after = text[text.rfind("; record "):].split("\n", 1)[1] if "\n" in text[text.rfind("; record "):] else ""
    if after.strip():
        return False                    # only blank lines may follow the last record (Kong F-4)
    for _, path in recs:
        try:
            if json.loads(Path(path).read_text()).get("result") != "PASS":
                return False
        except (OSError, ValueError):
            return False
    return True


# What stops a step that is the machine, not its tests, in the order they are judged: a full disk, as each tool
# says it (the C library's words for git, the shell and Swift, Python's [Errno 28], Rust's (os error 28), the
# errno's name; Orc-Moot #4108, D402), then an error from Xcode's shared compile cache, which a full disk can cause:
# a tagged error ("cannot create CAS filesystem ... [#CompilationCaching]", Orc-Moot #4125), a stored result that
# cannot be read back or replaced ("CAS error: unsupported compile result schema found", "failed to update cache: cache
# poisoned for ...", Orc-Moot #4138) (D406).
STOPS = (("disk", re.compile(r"No space left on device|\[Errno 28\]|\(os error 28\)|\bENOSPC\b")),
         ("cache", re.compile(r"error: (?:[^\n]*\[#CompilationCaching\]|failed to update cache: cache poisoned|CAS error:)")))
# A test run that finished prints its summary: Swift Testing's "Test run with N tests ... passed/failed", XCTest's
# "Executed N tests" (N at least 1: xcodebuild prints 0 for a bundle of Swift Testing tests), cargo's "test result:",
# pytest's "N failed ... in Ns". Its failures are the tests', whatever the compile cache said while it built (Orc-Moot
# #4239, D443: two "cache poisoned" lines, then 1409 tests ran and two failed). xcodebuild's "** TEST FAILED **" is
# no such line: it prints it when the build fails too.
TESTS_RAN = re.compile(r"Test run with \d+ tests?\b[^\n]* (?:passed|failed)|Executed [1-9]\d* tests?, with \d+ failures?"
                       r"|^test result: |\b\d+ (?:passed|failed)\b[^\n]* in [\d.]+s", re.M)


# zone-tool's line before a queue job's summary (print_done): how long the job waited for the build queue (D433).
QUEUED = re.compile(r"^zone-tool: queued (\d+) s, ran \d+ s \(job [^)\n]+\)\nzone-test: ", re.M)


def queued_seconds(text: str) -> int | None:
    """How long a step's zone-tool jobs waited in the build queue, summed, from the line each prints just before its
    summary; None when the step ran no queue job. A step's recorded seconds include this wait (#4212)."""
    waits = QUEUED.findall(text)
    return sum(int(wait) for wait in waits) if waits else None


def stopped_by(outcome: str, text: str) -> str | None:
    """What stopped a step that did not pass, when its output says it was the machine: "disk" or "cache". A cache
    error beside a test run that finished (TESTS_RAN) is not the stop: the tests failed (D443). Only Stage 2 reads
    this (stage2_steps); the outcome itself stays PASS, FAIL or HUNG, which Stages 5 and 6 judge by."""
    if outcome == "PASS":
        return None
    return next((kind for kind, said in STOPS
                 if said.search(text) and not (kind == "cache" and TESTS_RAN.search(text))), None)


def step_outcome(rc: int, text: str) -> str:
    # Nested zone-tool stderr can leak into the output, so use the last recognized HUNG, PASS, FAIL or BROKEN
    # verdict as the outer verdict rather than treating an earlier nested HUNG as decisive.
    last_verdict = None
    for line in text.splitlines():
        verdict = re.match(r"zone-test: (HUNG(?=$|:| \()|(?:PASS|FAIL|BROKEN)(?=$|[ :(]))", line.strip())
        if verdict:
            last_verdict = verdict[1]
    if rc == 124 or last_verdict == "HUNG":
        return "HUNG"
    return "PASS" if rc == 0 or records_pass(text) else "FAIL"


def step_results(tree: str | Path, steps: list[tuple[str, str]], env: dict[str, str], *,
                 concurrent: bool = True, on_result: Callable[[dict], None] | None = None,
                 keep_text: bool = False, group: str | None = None) -> list[dict]:
    """Run every step, concurrently by default, and time each through its output closing: "seconds", and "start"
    and "end" in epoch seconds to 0.1 (D564). A step whose output names zone-test records carries their paths as
    "records" (record_paths, D554). zone-tool's own run of the step's jobs is "ran" (R-26) and the build within it
    "build" (D585), each when the output gives it (step_timing). keep_text keeps each
    step's whole output under "text" (Stage 5 saves a failing step's log from it). A step that did not pass and
    whose output says the machine stopped it carries "stopped_by" (D402, D406). Given a group, each result carries
    it as "group" (D486)."""
    if not steps:
        return []
    procs = ((name, time.time(), subprocess.Popen(cmd, shell=True, cwd=tree, stdout=subprocess.PIPE,
                                                stderr=subprocess.STDOUT, text=True, env=env,
                                                start_new_session=True)) for name, cmd in steps)

    def finish(job):
        name, started, pr = job
        text = pr.communicate()[0] or ""
        ended = time.time()
        outcome = step_outcome(pr.returncode, text)
        result = {"name": name, "outcome": outcome, "seconds": ended - started, "start": round(started, 1),
                  "end": round(ended, 1), "tail": text.splitlines()[-30:]} \
            | ({"group": group} if group is not None else {})
        if paths := record_paths(text):
            result["records"] = paths
        if (waited := queued_seconds(text)) is not None:
            result["queued"] = waited
        result |= codeteam_step_timing.step_timing(text)
        if kind := stopped_by(outcome, text):
            result["stopped_by"] = kind
        return result | {"text": text} if keep_text else result

    if not concurrent:
        return serial_results(procs, finish, on_result, stop_steps)
    procs = list(procs)
    # A slow first step must not delay reading or timing the other steps.
    with ThreadPoolExecutor(max_workers=len(procs)) as pool:
        futures = [pool.submit(finish, proc) for proc in procs]
        try:
            for future in as_completed(futures):
                if on_result is not None:
                    on_result(future.result())
        except BaseException:
            stop_steps(procs)       # else the pool's shutdown waits for every running step to end
            raise
        return [future.result() for future in futures]


def stop_steps(procs) -> None:
    """Stop the steps still running, each its whole process group (they start in their own sessions), when the run is
    interrupted: a land stopped by SIGTERM or Ctrl-C (Orc-Moot #4053, D382). A step's queued build job is the build
    queue's and is left to it."""
    for _, _, pr in procs:
        if pr.poll() is None:
            try:
                os.killpg(pr.pid, signal.SIGTERM)
            except OSError:
                pass


def step_lines(result: dict) -> list[str]:
    lines = [f"{result['outcome']} {result['name']} ({result['seconds']:.0f} s)"]
    if result["outcome"] != "PASS":
        lines.extend(f"  | {line}" for line in result["tail"])
    return lines


def run_steps(tree: str | Path, steps: list[tuple[str, str]], env: dict[str, str], *,
              concurrent: bool = True, on_result: Callable[[dict], None] | None = None) -> tuple[bool, list[str]]:
    """Run every step without a time limit, concurrently by default; exit 124 or a final HUNG verdict fails the batch."""
    results = step_results(tree, steps, env, concurrent=concurrent, on_result=on_result)
    return all(result["outcome"] == "PASS" for result in results), [line for result in results for line in step_lines(result)]


def lane_rec(team, zone):
    for lane in team.m.get("lanes", []):
        if (lane.get("name") or os.path.basename(lane.get("path", ""))) == zone:
            return lane
    return {}


def test_folder(tree: str | Path, folder: str, path_lane: bool) -> bool:
    if folder.strip("/") in ("", "."):
        return False                    # a whole-repo lane has no test folder of its own
    p = Path(tree) / folder
    if not p.is_dir():
        return False
    return path_lane or any((p / m).exists() for m in ("Package.swift", "Cargo.toml", "pyproject.toml", "tests", "Tests")) \
        or any(f"/{t}/" in f"/{folder}/" for t in ("tests", "Tests", "__tests__"))


TEST_TEMPLATE = "make --no-print-directory zone-test-one DIR={dir} CLASS={cls}"


def zone_tests(team, tree, zone, cls, group="unit", files=(), roots=None):
    """A zone's test steps: its lane's own `test` command when the manifest gives one (forge), run through the build
    queue; otherwise one zone-test-one per test root: roots when the caller gives them (zit_passes' roots of a zone
    the manifest does not name), else each test root of the zone that files, what the landing changed, reach
    (test_folders: a package, a crate, a tests folder or the zone's own path, a two-port kit's rust/ crate, and the
    packages below a plain owned folder that hold a changed file; with no files, every owned root). Owned files and
    plain folders (Makefile, scripts/, Hooks/) are walls, not tests: the type check covers them. (2026-11-08: forge's
    tooling lane owns ten such paths, and each was run as a test.)"""
    lane = lane_rec(team, zone)
    if lane.get("test"):
        cmd = (f"{HERE / 'zone-tool'} job submit --class {cls} --wait 0 --key {shlex.quote(lane_test_key(zone, group))} -- "
               f"sh -c {shlex.quote(lane['test'])}")
        return [(f"tests {zone} (its lane's test)", cmd)]
    tmpl = team.c("test", TEST_TEMPLATE)
    steps = []
    for d in test_folders(team, tree, zone, group, files) if roots is None else roots:
        cmd = tmpl.replace("{dir}", shlex.quote(d)).replace("{zone}", shlex.quote(zone)).replace("{cls}", cls)
        steps.append((f"tests {zone} ({d})", cmd))          # plain replace: templates hold shell braces (tessera)
    return steps


def changed_roots(tree: str | Path, folder: str, files: Iterable[str]) -> list[str]:
    """The packages below an owned folder that hold a file the landing changed: for each changed file under it, the
    outermost folder between the two with a Package.swift, Cargo.toml or pyproject.toml. A file directly in the
    folder, or in no package, adds nothing: the type check covers it. A folder that only holds a tests folder is no
    root here: moot's test command runs packages only, so for scripts/repo_sync Stage 2 asked for a record no command
    could make (Orc-Moot #4528, D527)."""
    d = folder.strip("/")
    if d in ("", ".") or any(c in d for c in "*?["):
        return []
    roots = []
    for f in files:
        if not f.startswith(d + "/"):
            continue
        parts = f[len(d) + 1:].split("/")[:-1]
        for i in range(1, len(parts) + 1):
            candidate = d + "/" + "/".join(parts[:i])
            if any((Path(tree) / candidate / m).is_file() for m in ("Package.swift", "Cargo.toml", "pyproject.toml")):
                roots.append(candidate)
                break
    return list(dict.fromkeys(roots))


def _own_path(lane, d):
    """Whether folder d is a test root by being the lane's path: a glob lane's every folder, else only its own path."""
    # Only the lane's own path is a test root by being its path; an owned folder (moot-mgr's docs/specs/moot-mgr)
    # needs a package or a tests folder like any other (Orc-Moot #3844, 2026-11-11).
    own = lane.get("path", ".").strip("/") or "."
    return "glob" in lane or (own != "." and d.strip("/") == own)


def _skipped(d, skip):
    """Whether folder d matches one of the skip_tests globs (skip)."""
    return any(fnmatch.fnmatch(d.strip("/"), g.strip("/")) for g in skip)


def _owned_roots(team, tree, zone, skip, files):
    """The zone's owned folders that are test roots, then below each owned folder that is not, the packages holding
    a changed file (changed_roots), in that order and leaving out the skipped ones."""
    lane = lane_rec(team, zone)
    owned = team.zones.get(zone, [])
    roots = [d for d in owned if test_folder(tree, d, _own_path(lane, d)) and not _skipped(d, skip)]
    for d in owned:
        if d not in roots and files:
            roots += [r for r in changed_roots(tree, d, files) if r not in roots and not _skipped(r, skip)]
    return roots


def _with_rust(tree, roots, skip):
    """Each root followed by its two-port kit's rust/ crate (nested_crate_root), unless that crate is already listed
    or skipped."""
    with_rust = []
    for d in roots:
        rust = nested_crate_root(tree, d)
        extra = rust and rust not in roots and rust not in with_rust and not _skipped(rust, skip)
        with_rust += [d] + ([rust] if extra else [])
    return with_rust


def _reached(team, tree, roots, files):
    """The roots, in order, that a changed file reaches: code through each root's scope_dirs at reach's depth (cached
    per folder), a document only through doc_entries."""
    zt, depth = zone_tool(), None if team.c("reach", "direct") == "chain" else 1
    scopes = {}

    def scope(d):
        if d not in scopes:
            scopes[d] = zt.scope_dirs(Path(tree), d, depth=depth)
        return scopes[d]

    def is_package(d):
        return any((Path(tree) / d / m).is_file() for m in ("Package.swift", "Cargo.toml"))
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    code = [f for f in files if not f.endswith(docs)]
    papers = [f for f in files if f.endswith(docs)]
    reached = set(reached_roots(roots, code, scope)) | set(
        reached_roots(roots, papers, lambda d: doc_entries(d, scope(d), is_package)))
    return [d for d in roots if d in reached]


def test_folders(team: Team, tree: str | Path, zone: str, group: str, files: Iterable[str] = ()) -> list[str]:
    """The zone's test roots: each owned folder that is one, and below an owned folder that is not (a whole-repo lane's
    tools/, scripts/, distribution/), the packages that hold a file the landing changed (files; changed_roots, D527).
    Creator for Bob, #4276, Q-tooling-roots (c), 2026-11-14: moot tooling's packages ran at no landing stage, and Bob's
    rule is to test the changed kit at landing; a landing that touches no such root runs none of them. With files, each
    root is followed by its two-port kit's rust/ crate (nested_crate_root), and only the roots whose dependency scope
    (zone-tool's scope_dirs at reach's depth) holds a changed file are kept (reached_roots; Bob's ruling on creator
    #4379, D491), in both groups. A document (docs_only_suffixes) reaches a root only through the root's own folder or a
    folder that is no other package (doc_entries, D509): a dependency's AGENTS.md is not its dependents'. With no files
    (validation), every root."""
    skip = team.c("skip_tests", []) if group == "unit" else []   # integration folders participate in Stage 2
    files = list(files)
    roots = _owned_roots(team, tree, zone, skip, files)
    if not files:
        return roots
    return _reached(team, tree, _with_rust(tree, roots, skip), files)


def team_env(team, group="unit"):
    """The team environment, explicit test group and build-queue hang settings, with CARGO_INCREMENTAL=0 whatever the
    team's [env] says. None leaves the suite to choose its group."""
    # Set and empty defeats make's ?= timeout/cache defaults; a team's explicit [env] flags still take precedence.
    env = dict(os.environ, ZONE_TEST_ONE_FLAGS="", ZONE_TEST_FLAGS="")
    # {root} and {home} as v1 expands them for sessions (aimodel's MOOT_CHECKOUT = "{root}/moot/current" reached its
    # gate unexpanded, and 344 tests errored on the literal path)
    explicit = team.m.get("env", {})
    env.update({k: os.path.expanduser(str(v).replace("{root}", str(team.root)).replace("{home}", str(team.root / "team")))
                for k, v in explicit.items()})
    # [land]'s hang_min and hang_cpu_pct replace an inherited value but not one the team's [env] names itself.
    env.update({k: v for k, v in hang_settings(team.cfg).items() if k not in explicit})
    if "PYTHONDONTWRITEBYTECODE" not in explicit:
        # The landing tool's trees outlive a run: a bytecode cache one run writes, a later test that reads the tree
        # finds (Orc-Aimodel #4014, D367).
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Over a team's [env]: a landing builds once in a fresh or warm tree, so incremental data is overhead (half or
    # more of a cargo-target: tessera, 4.4 of 8.2 GB and 6.3 of 8.6 GB) and sccache cannot cache incremental compiles.
    # Sessions get their env from their launch scripts, not here, so they keep the team's value.
    env["CARGO_INCREMENTAL"] = "0"
    if group:
        env["GROUP"] = env["CODETEAM_TEST_GROUP"] = group
    else:
        env.pop("GROUP", None)
        env.pop("CODETEAM_TEST_GROUP", None)
    env.update({"MAKEFILES": str(HERE.parent / "zone" / "zone.mk"), "CODETEAM_HOME": str(HERE.parent),
                "ZONE_JOB_WAIT": "0",           # the gate waits for its queued tests however long (0: no limit)
                "ZONE_CHECK": "0", "CODETEAM_LANDING": "1", "CODETEAM_MANIFEST": str(team.manifest)})
    if "TMPDIR" not in team.m.get("env", {}):     # like an agent's scratchpad: tests may refuse /var/folders
        tmp = team.dir / "tmp"
        if not tmp.is_dir():
            tmp.mkdir(parents=True, exist_ok=True)
            subprocess.run(["tmutil", "addexclusion", str(tmp)], capture_output=True)
        env["TMPDIR"] = f"{tmp}/"
    return env


def default_check(lt):
    p = Path(lt)
    if run(lt, "make", "-n", "check", check=False).returncode == 0:
        return "make --no-print-directory check"
    if (p / "Cargo.toml").exists():
        return "cargo check --workspace --all-targets"
    if (p / "Package.swift").exists():
        return "swift build --build-tests"
    if list(p.glob("**/*.py"))[:1]:
        return f"{HERE / 'py-syntax-check'}"
    return ""
