from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The log lines that say what ran and how it ended: cargo's "Running <binary>" and "test result:", XCTest's
# "Executed N tests", pytest's "N passed" and "N failed".
_SUMMARY = r"^\s*Running |test result:|Executed \d+ tests?|\b\d+ (passed|failed)\b"
# How far below the folder top the walk looks for test roots no named zone owns (crates/<name>/tests is level 3).
_DEPTH = 3


def zit_passes(team: Team, folder: Path, zone: str) -> bool:
    """The zone's integration steps, run in its folder through the build queue as class post. A zone the manifest
    does not name (orc, SPEC v5.5 §2) tests the roots of the whole repository that no named zone owns. With no step,
    print `zit <zone>: no zone integration tests` and pass. Otherwise print run_steps' lines, then for each test record
    the run wrote, `  ran <key>:` and its log's summary lines (Running, test result, Executed, N passed/failed), or its
    counts when the log is gone; return whether every step passed."""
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
    _print_records(folder, start)
    return ok


def _unowned_roots(team: Team, folder: Path) -> list[str]:
    """The test roots under folder, relative and sorted, that are neither a named zone's path nor inside one."""
    owned = [p.strip("/") for paths in team.zones.values() for p in paths]
    roots: list[str] = []
    _walk(folder, folder, "", 1, owned, roots)
    return sorted(roots)


def _walk(folder: Path, here: Path, rel: str, depth: int, owned: list[str], roots: list[str]) -> None:
    """Add to roots each test root at or below here; a directory that holds an owned path is descended, not taken."""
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
        elif depth < _DEPTH:
            _walk(folder, entry, d, depth + 1, owned, roots)


def _inside(d: str, owned: list[str]) -> bool:
    """d is an owned path (a glob matches it) or lies below one; a zone owning "." owns everything."""
    parts = d.split("/")
    prefixes = ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]
    return any(p in ("", ".") or any(host.fnmatch.fnmatch(prefix, p) for prefix in prefixes) for p in owned)


def _holds(d: str, owned: list[str]) -> bool:
    """An owned path lies below d."""
    n = len(d.split("/"))
    return any(len(p.split("/")) > n and host.fnmatch.fnmatch(d, "/".join(p.split("/")[:n])) for p in owned)


def _print_records(folder: Path, start: float) -> None:
    """Print each test record in folder written at or after start, by key: its log's summary lines, or its counts
    when the log is missing. A record that is not JSON is skipped."""
    records = []
    for path in folder.glob(".test-record-*.json"):
        if path.stat().st_mtime < start:
            continue
        try:
            records.append((path, host.json.loads(path.read_text())))
        except ValueError:
            continue
    for path, record in sorted(records, key=lambda item: item[1]["key"]):
        print(f"  ran {record['key']}:")
        try:
            text = (path.parent / record["log"]).read_text()
            lines = [line.strip() for line in text.splitlines() if host.re.search(_SUMMARY, line)]
        except FileNotFoundError:
            lines = record["counts"]
        for line in lines:
            print(f"    {line}")
