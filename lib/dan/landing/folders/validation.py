from __future__ import annotations

import fnmatch
import json
import re
from contextvars import ContextVar
from errno import ENOENT
from pathlib import Path

from dan.landing.checks.selected_nothing_cause import selected_nothing_cause
from dan.landing.features.producers_stand import producers_stand
from dan.landing.features.revision_key import revision_key
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.folders.roots import missing_root_files
from dan.landing.folders.timings import zit_log_lines, zit_slow_tests
from dan.landing.landing.checks import zone_tests
from dan.landing.landing.roots import test_folder
from dan.landing.landing.steps import no_check_judge, run_steps
from dan.landing.landing.workspace import team_env
from dan.landing.landing.zone_integration_steps import zone_integration_steps
from dan.landing.reach.paths import touches_zone
from dan.landing.review.records import read_landing_rows
from dan.landing.review.zit_verdict import zit_verdict
from dan.landing.shared.commands import now
from dan.landing.validation.changes import changed_since
from dan.paths.build_output_dirs import BUILD_OUTPUT_DIRS
from dan.paths.skipped_folder import skipped_folder
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import children


def standing_zit_pass(
    ports: LandingPorts, team: Team, zone: str, tip: str, revisions: dict[str, str] | None = None,
) -> str | None:
    """The commit P of landed.log's last G4 row for zone/<zone> (a row with "passed") when that row passed and the
    files changed from P to tip touch nothing G4 ran on, the zone folder's paths (zone_folder_paths: the whole tree
    for orc) (SPEC v5.5 §1 principle 7, §6 step 5) and the producer revisions of a run merged with producers still
    stand against the row's (producers_stand, §17A step 5); else None, also when git cannot say what changed."""
    row = next((row for row in reversed(read_landing_rows(team, ports=ports))
                if zit_verdict(row, zone) is not None), None)
    if not row or not zit_verdict(row, zone):
        return None
    changed = changed_since(ports, team, row["commit"], tip)
    if changed is None or touches_zone({zone: zone_folder_paths(ports, team, zone)}, changed, zone):
        return None
    if not producers_stand(ports, team, zone, row.get("revision", ""), revisions or {}):
        return None
    return row["commit"]


def zone_run_tip(ports: LandingPorts, folder: Path) -> str:
    """The commit a run on the zone alone tests: the folder's HEAD, which stays put when a join moves zone/<zone>
    during the run."""
    return ports.history_report(["rev-parse", "HEAD"], folder).stdout.strip()


def plain_zit_run(
    ports: LandingPorts, team: Team, folder: Path, zone: str, merge: str | None,
    feature: tuple[str, dict[str, str]] | None = None,
) -> bool:
    """G4 without ccjin: zit_passes. A zone run alone first asks standing_zit_pass for its tip (the folder's HEAD):
    a standing pass is carried and nothing runs (SPEC v5.5 §6 step 5); else zit_passes runs and its G4 row (the tip,
    passed, with the passing run's test record paths as "result_ids") goes to landed.log. A set run (merge) only runs
    zit_passes. A run in a producer folder (feature: the zone's tip and the producer revisions) is carried and logged
    for that tip, with the revisions' key."""
    if merge:
        return zit_passes(ports, team, folder, zone)
    tip, revisions = feature or (zone_run_tip(ports, folder), {})
    carried = standing_zit_pass(ports, team, zone, tip, revisions)
    if carried:
        print(f"zit {zone}: carried from {carried}: nothing in the zone's reach changed")
        return True
    receipts: list[str] = []
    token = _RECEIPTS.set((zone_run_tip(ports, folder) if feature else tip, receipts))
    try:
        passed = zit_passes(ports, team, folder, zone)
    finally:
        _RECEIPTS.reset(token)
    team.log({"time": now(ports), "zit": f"zone/{zone}", "commit": tip, "passed": passed,
              **({"result_ids": receipts} if receipts else {}),
              **({"revision": revision_key(revisions)} if revisions else {})})
    return passed


# make's error when the Makefile has no such target, in each quoting GNU make uses (`x', 'x', ‘x’).
_NO_TEST_TARGET = r"No rule to make target [`'‘]test-one['’]"
# The names make looks for, in its order.
_MAKEFILES = ("GNUmakefile", "makefile", "Makefile")
_SKIPPED = frozenset(BUILD_OUTPUT_DIRS)
_RECEIPTS: ContextVar[tuple[str, list[str]]] = ContextVar("zit_receipts")


def zit_passes(ports: LandingPorts, team: Team, folder: Path, zone: str) -> bool:
    if zone in team.zones:
        steps = zone_integration_steps(ports, team, folder, zone, "post")
    else:
        steps = zone_tests(ports, team, folder, zone, "post", group="integration", roots=_unowned_roots(ports, team, folder))
    if not steps:
        return selected_nothing(ports, team, folder, zone)
    lacks = _could_not_start(ports, team, folder)
    for line in lacks:
        print(f"zit {zone}: could not start: {line}")
    return not lacks and _run_and_report(ports, team, folder, zone, steps)


def _run_and_report(ports: LandingPorts, team: Team, folder: Path, zone: str, steps: list) -> bool:
    """Run steps (a SKIPPED one fails for a zone holding an integration test file: no_check_judge), print run_steps'
    lines, hand its results to zit_slow_tests (a flag, never a hold), print each test record the run wrote
    (_print_records), then a `could not start: no test target` line for each failed record whose make had no test-one.
    Passed steps whose records all say NO TESTS selected nothing (selected_nothing); else whether all passed and no record lacked test-one,
    handing the record paths of a pass to plain_zit_run when it captures them: those the passing steps named, else
    those of this run's clean integration PASS records, exit 0, of the HEAD read before the run."""
    start = ports.clock.now()
    step_results = []
    judge = no_check_judge(ports, team, lambda name: zone, lambda: ports.tree_files(team, folder), step_results.append)
    ok, lines = run_steps(ports, folder, steps, team_env(ports, team, "integration"), on_result=judge)
    for line in lines:
        print(line)
    zit_slow_tests(ports, team, folder, zone, step_results)
    records: list[tuple[Path, dict]] = []
    results, no_target = _print_records(ports, folder, start, records)
    for key in no_target:
        print(f"zit {zone}: could not start: no test target: the Makefile in {folder} has no test-one ({key})")
    if ok and results and all(result == "NO TESTS" for result in results):
        return selected_nothing(ports, team, folder, zone)
    passed = ok and not no_target
    if passed and (pending := _RECEIPTS.get(None)) is not None:
        head, receipts = pending
        receipts.extend(dict.fromkeys(
            [path for result in step_results if result["outcome"] == "PASS" for path in result.get("records", ())]
            or [str(path) for path, record in records
                if (record.get("result"), record.get("exit"), record.get("group"), record.get("clean"),
                    record.get("commit")) == ("PASS", 0, "integration", True, head)]))
    return passed


def selected_nothing(ports: LandingPorts, team: Team, folder: Path, zone: str) -> bool:
    cause = selected_nothing_cause(ports, team, folder, zone)
    print(f"zit {zone}: FAIL: {cause}" if cause else f"zit {zone}: no zone integration tests")
    return cause is None


def _could_not_start(ports: LandingPorts, team: Team, folder: Path) -> list[str]:
    """What folder lacks that the run needs: the repo's Makefile when folder has none of make's names, then the root
    files (missing_root_files: globs expanded on team.repo's disk, makefiles left out) that exist in the repo and not
    in folder."""
    lacks = []
    repo_names = {entry.name for entry in children(team.repo, ports=ports)}
    folder_names = {entry.name for entry in children(folder, ports=ports)}
    repo_makefile = next((name for name in _MAKEFILES if name in repo_names), None)
    if repo_makefile and not folder_names.intersection(_MAKEFILES):
        lacks.append(f"no Makefile in {folder} (the repo has {repo_makefile})")
    missing = missing_root_files(ports, team, folder, skip=_MAKEFILES)
    if missing:
        lacks.append(f"folder too narrow: {folder} lacks {', '.join(missing)} that the repo has")
    return lacks


def _unowned_roots(ports: LandingPorts, team: Team, folder: Path) -> list[str]:
    """The test roots under folder, relative and sorted, not at or below any named zone's path, the integration and
    validation test folders (tests/integration, tests/validation by default: RITs run at G7 and validation at G9,
    never as a zone's ZITs, rule 11) and the [land] zit_skip globs (what orc never tests: vendored code, say)."""
    walls = [team.c("integration_tests", "tests/integration"), team.c("validation_tests", "tests/validation"),
             *team.c("zit_skip", [])]
    owned = [p.strip("/") for paths in team.zones.values() for p in paths] + [p.strip("/") for p in walls]
    roots: list[str] = []
    _walk(ports, folder, folder, "", owned, roots)
    return sorted(roots)


def _walk(ports: LandingPorts, folder: Path, here: Path, rel: str, owned: list[str], roots: list[str]) -> None:
    try:
        entries = [entry for entry in ports.files.glob(here, '*') if ports.files.is_dir(entry)]
    except OSError:
        return
    for entry in entries:
        if skipped_folder(entry.name, _SKIPPED):
            continue
        d = f"{rel}/{entry.name}" if rel else entry.name
        if _inside(d, owned):
            continue
        if not _holds(d, owned) and test_folder(ports, folder, d, False):
            roots.append(d)
        else:
            _walk(ports, folder, entry, d, owned, roots)


def _inside(d: str, owned: list[str]) -> bool:
    """d is an owned path (a glob matches it) or lies below one; a zone owning "." owns everything."""
    parts = d.split("/")
    prefixes = ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]
    return any(p in ("", ".") or any(fnmatch.fnmatch(prefix, p) for prefix in prefixes) for p in owned)


def _holds(d: str, owned: list[str]) -> bool:
    """An owned path lies below d."""
    n = len(d.split("/"))
    return any(len(p.split("/")) > n and fnmatch.fnmatch(d, "/".join(p.split("/")[:n])) for p in owned)


def _print_records(
    ports: LandingPorts, folder: Path, start: float, records: list[tuple[Path, dict]],
) -> tuple[list[str | None], list[str]]:
    """Print each test record in folder written at or after start, by key: `    no tests` for a NO TESTS record, else
    its log's lines from zit_log_lines (plain summaries, then each failing file of a FAIL), or, when the log is missing,
    its counts and then a `failing: <file>` line for each of its failing_files. A record that is not JSON is skipped.
    Return each printed record's result, and the keys of the FAIL records whose log says make found no test-one
    target. Each record read is appended to records with its path."""
    for path in ports.files.glob(folder, '.test-record-*.json'):
        if ports.files.info(path).mtime < start:
            continue
        try:
            records.append((path, json.loads(ports.files.read_text(path))))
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
            text = ports.files.read_text(path.parent / record["log"])
        except OSError as exc:
            if exc.errno != ENOENT:
                raise
            lines = record["counts"] + [f"failing: {file}" for file in record.get("failing_files", [])]
        else:
            lines = zit_log_lines(text, record.get("result") == "FAIL")
            if record.get("result") == "FAIL" and re.search(_NO_TEST_TARGET, text):
                no_target.append(record["key"])
        for line in lines:
            print(f"    {line}")
    return results, no_target
