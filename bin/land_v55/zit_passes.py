from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# make's error when the Makefile has no such target, in each quoting GNU make uses (`x', 'x', ‘x’).
_NO_TEST_TARGET = r"No rule to make target [`'‘]test-one['’]"
# The names make looks for, in its order.
_MAKEFILES = ("GNUmakefile", "makefile", "Makefile")


def zit_passes(team: Team, folder: Path, zone: str) -> bool:
    """The zone's integration steps, run in its folder through the build queue as class post; a named zone's from
    zone_zit_steps (a kinds-on lane with no `test` command and loose owned tests: the root run). A zone the manifest does not name
    (orc, SPEC v5.5 §2) tests the roots of the whole repository that no named zone owns, leaving out the team's
    integration and validation test folders (integration_tests, validation_tests; tests/integration and tests/validation
    by default) and the manifest's [land] zit_skip globs (vendored code, say). With no step, print `zit <zone>: no zone
    integration tests` and pass. Before running, check the folder can start the run: a Makefile when the repo has one,
    and every root file the repo has; each lack prints a `could not start` line and fails. Else _run_and_report."""
    if zone in team.zones:
        steps = host.zone_zit_steps(team, folder, zone)
    else:
        steps = host.zone_tests(team, folder, zone, "post", group="integration", roots=_unowned_roots(team, folder))
    if not steps:
        print(f"zit {zone}: no zone integration tests")
        return True
    lacks = _could_not_start(team, folder)
    for line in lacks:
        print(f"zit {zone}: could not start: {line}")
    if lacks:
        return False
    return _run_and_report(team, folder, zone, steps)


def _run_and_report(team: Team, folder: Path, zone: str, steps: list) -> bool:
    """Run steps, print run_steps' lines, hand its step results to zit_slow_tests (a flag over the R-35 limit, pass
    or fail, never a hold), then print each test record the run wrote (_print_records), then a `could not start: no
    test target` line for each failed record whose make had no test-one. When the steps passed and every record is
    NO TESTS (the run started and found no ZITs, settled S-34), print `zit <zone>: no zone integration tests` and
    pass; otherwise return whether every step passed and no record lacked test-one."""
    start = host.time.time()
    step_results = []
    ok, lines = host.run_steps(folder, steps, host.team_env(team, "integration"), on_result=step_results.append)
    for line in lines:
        print(line)
    host.zit_slow_tests(team, folder, zone, step_results)
    results, no_target = _print_records(folder, start)
    for key in no_target:
        print(f"zit {zone}: could not start: no test target: the Makefile in {folder} has no test-one ({key})")
    if ok and results and all(result == "NO TESTS" for result in results):
        print(f"zit {zone}: no zone integration tests")
        return True
    return ok and not no_target


def _could_not_start(team: Team, folder: Path) -> list[str]:
    """What folder lacks that the run needs: the repo's Makefile when folder has none of make's names, then the root
    files (expanded as zone_folder_paths does, makefiles left out) that exist in the repo and not in folder."""
    lacks = []
    repo_names = {entry.name for entry in team.repo.iterdir()}
    folder_names = {entry.name for entry in folder.iterdir()}
    repo_makefile = next((name for name in _MAKEFILES if name in repo_names), None)
    if repo_makefile and not folder_names.intersection(_MAKEFILES):
        lacks.append(f"no Makefile in {folder} (the repo has {repo_makefile})")
    missing = [path for p in team.c("root_files", [])
               for path in (sorted(host.glob.glob(p, root_dir=team.repo)) if any(ch in p for ch in "*?[") else [p])
               if path not in _MAKEFILES and (team.repo / path).exists() and not (folder / path).exists()]
    if missing:
        lacks.append(f"folder too narrow: {folder} lacks {', '.join(missing)} that the repo has")
    return lacks


def _unowned_roots(team: Team, folder: Path) -> list[str]:
    """The test roots under folder, relative and sorted, not at or below any named zone's path, the integration and
    validation test folders (tests/integration, tests/validation by default: RITs run at G7 and validation at G9,
    never as a zone's ZITs, rule 11) and the [land] zit_skip globs (what orc never tests: vendored code, say)."""
    walls = [team.c("integration_tests", "tests/integration"), team.c("validation_tests", "tests/validation"),
             *team.c("zit_skip", [])]
    owned = [p.strip("/") for paths in team.zones.values() for p in paths] + [p.strip("/") for p in walls]
    roots: list[str] = []
    _walk(folder, folder, "", owned, roots)
    return sorted(roots)


def _walk(folder: Path, here: Path, rel: str, owned: list[str], roots: list[str]) -> None:
    """Add to roots each test root at or below here, at any depth; a directory that holds an owned path is descended,
    not taken, and a taken root is not descended."""
    try:
        entries = [entry for entry in here.glob("*") if entry.is_dir()]
    except OSError:
        return
    for entry in entries:
        if entry.name.startswith(".") or entry.name in host.BUILD_OUTPUT_DIRS:
            continue
        d = f"{rel}/{entry.name}" if rel else entry.name
        if _inside(d, owned):
            continue
        if not _holds(d, owned) and host.test_folder(folder, d, False):
            roots.append(d)
        else:
            _walk(folder, entry, d, owned, roots)


def _inside(d: str, owned: list[str]) -> bool:
    """d is an owned path (a glob matches it) or lies below one; a zone owning "." owns everything."""
    parts = d.split("/")
    prefixes = ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]
    return any(p in ("", ".") or any(host.fnmatch.fnmatch(prefix, p) for prefix in prefixes) for p in owned)


def _holds(d: str, owned: list[str]) -> bool:
    """An owned path lies below d."""
    n = len(d.split("/"))
    return any(len(p.split("/")) > n and host.fnmatch.fnmatch(d, "/".join(p.split("/")[:n])) for p in owned)


def _print_records(folder: Path, start: float) -> tuple[list[str | None], list[str]]:
    """Print each test record in folder written at or after start, by key: `    no tests` for a NO TESTS record, else
    its log's lines from zit_log_lines (plain summaries, then each failing file of a FAIL), or, when the log is missing,
    its counts and then a `failing: <file>` line for each of its failing_files. A record that is not JSON is skipped.
    Return each printed record's result, and the keys of the FAIL records whose log says make found no test-one
    target."""
    records = []
    for path in folder.glob(".test-record-*.json"):
        # Only this zit's own runs: team_env sets ZONE_TEST_ONE_FLAGS empty, so zone.mk's `?= --cached --single` does not
        # apply and each step writes its record after start. A team whose [env] sets ZONE_TEST_ONE_FLAGS itself can bring
        # --cached back; a step answered from an older record then prints no `ran` line here.
        if path.stat().st_mtime < start:
            continue
        try:
            records.append((path, host.json.loads(path.read_text())))
        except ValueError:
            continue
    results, no_target = [], []
    for path, record in sorted(records, key=lambda item: item[1]["key"]):
        print(f"  ran {record['key']}:")
        results.append(record.get("result"))
        if record.get("result") == "NO TESTS":
            print("    no tests")
            continue
        try:
            text = (path.parent / record["log"]).read_text()
        except FileNotFoundError:
            lines = record["counts"] + [f"failing: {file}" for file in record.get("failing_files", [])]
        else:
            lines = host.zit_log_lines(text, record.get("result") == "FAIL")
            if record.get("result") == "FAIL" and host.re.search(_NO_TEST_TARGET, text):
                no_target.append(record["key"])
        for line in lines:
            print(f"    {line}")
    return results, no_target
