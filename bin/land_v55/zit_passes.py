from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The log lines that say what ran and how it ended: cargo's "Running <binary>" and "test result:", XCTest's
# "Executed N tests", pytest's "N passed" and "N failed".
_SUMMARY = r"^\s*Running |test result:|Executed \d+ tests?|\b\d+ (passed|failed)\b"


def zit_passes(team: Team, folder: Path, zone: str) -> bool:
    """The zone's integration steps, run in its folder through the build queue as class post. A zone the manifest
    does not name (orc, SPEC v5.5 §2) tests the roots of the whole repository that no named zone owns. With no step,
    print `zit <zone>: no zone integration tests` and pass. Otherwise print run_steps' lines, then for each test record
    the run wrote, `  ran <key>:` and its log's summary lines (Running, test result, Executed, N passed/failed), or its
    counts when the log is gone, or for a NO TESTS record (zone-tool: the run ran no test) only `    no tests`; return
    whether every step passed and no record the run wrote is NO TESTS."""
    if zone in team.zones:
        steps = host.zone_tests(team, folder, zone, "post", group="integration")
    else:
        steps = host.zone_tests(team, folder, zone, "post", group="integration", roots=_unowned_roots(team, folder))
    if not steps:
        print(f"zit {zone}: no zone integration tests")
        return True
    start = host.time.time()
    ok, lines = host.run_steps(folder, steps, host.team_env(team, "integration"))
    for line in lines:
        print(line)
    return _print_records(folder, start) and ok


def _unowned_roots(team: Team, folder: Path) -> list[str]:
    """The test roots under folder, relative and sorted, that are neither a named zone's path nor inside one."""
    owned = [p.strip("/") for paths in team.zones.values() for p in paths]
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


def _print_records(folder: Path, start: float) -> bool:
    """Print each test record in folder written at or after start, by key: `    no tests` for a NO TESTS record, else
    its log's summary lines, or its counts when the log is missing. A record that is not JSON is skipped. Return
    whether none of them is NO TESTS."""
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
    ran_tests = True
    for path, record in sorted(records, key=lambda item: item[1]["key"]):
        print(f"  ran {record['key']}:")
        if record.get("result") == "NO TESTS":
            print("    no tests")
            ran_tests = False
            continue
        try:
            text = (path.parent / record["log"]).read_text()
            lines = [line.strip() for line in text.splitlines() if host.re.search(_SUMMARY, line)]
        except FileNotFoundError:
            lines = record["counts"]
        for line in lines:
            print(f"    {line}")
    return ran_tests
