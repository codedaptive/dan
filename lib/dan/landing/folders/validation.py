from __future__ import annotations

import fnmatch
import json
import re
from collections.abc import Callable
from errno import ENOENT
from pathlib import Path

from dan.landing.folders.copy_root_files import MAKEFILES
from dan.landing.folders.failed_ids import failed_ids
from dan.landing.folders.g4_pass_stands import g4_pass_stands
from dan.landing.folders.partners_at_base import partners_at_base
from dan.landing.folders.roots import missing_root_files
from dan.landing.folders.selected_nothing_cause import selected_nothing_cause
from dan.landing.folders.timings import zit_log_lines, zit_slow_tests
from dan.landing.landing.checks import zone_tests
from dan.landing.landing.file_test_steps import file_test_steps
from dan.landing.landing.refusal_notice import refusal_notice
from dan.landing.landing.roots import lane_rec, test_folder, test_folders
from dan.landing.landing.steps import no_check_judge, run_steps
from dan.landing.landing.workspace import team_env
from dan.landing.queue.units import root_run_step, unit_plan
from dan.landing.shared.commands import now
from dan.paths.is_build_output import is_build_output
from dan.paths.moves import folder_kind
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.testsel.kinds import kinds_by_name
from dan.zone.storage import children


def standing_zit_pass(ports: LandingPorts, team: Team, zone: str, tip: str) -> str | None:
    """The last G4 commit if the zone passed alone and that pass still covers tip, else None."""
    row = g4_pass_stands(ports, team, zone, tip)
    return row["commit"] if row is not None and "with" not in row else None


def zone_run_tip(ports: LandingPorts, folder: Path, zone: str) -> str:
    """The tip tested by a run on the zone alone."""
    return ports.history_report(["rev-parse", f"zone/{zone}"], folder).stdout.strip()


def plain_zit_run(
    ports: LandingPorts, team: Team, folder: Path, zone: str, merge: str | None, *, partners: list[str] | None = None,
    failed: list[str] | None = None, reds: Callable[[set[str], str], set[str]] | None = None,
    refused: list[str] | None = None, selection_errors: list[str] | None = None,
) -> bool:
    """G4 without ccjin. Carry a standing zone pass or log the verdict after filtering base reds in landed.log.
    Set runs filter the same failures but neither carry nor log. failed receives the remaining ids.
    Refusals notify the tool owner and return reasons in refused. Only a pure refusal skips the verdict."""
    tip = merge or zone_run_tip(ports, folder, zone)
    carried = None if merge else standing_zit_pass(ports, team, zone, tip)
    if carried and (not partners or partners_at_base(ports, team, partners, carried)):
        print(f"zit {zone}: carried from {carried}: nothing in the zone's reach changed")
        return True
    ids: list[str] = []
    reasons: list[str] = []
    passed = zit_passes(ports, team, folder, zone, failed=ids, refused=reasons, selection_errors=selection_errors)
    for reason in dict.fromkeys(reasons):
        refusal_notice(ports, team, tip, reason)
    if refused is not None:
        refused.extend(reasons)
    if ids and reds is not None:
        ids = sorted(reds(set(ids), tip))
        passed = not ids and not reasons
    if reasons and not ids:
        return False
    if failed is not None:
        failed.extend(ids)
    if not merge:
        team.log({"time": now(ports), "zit": f"zone/{zone}", "commit": tip, "tip": tip, "passed": passed})
    return passed


_NO_TEST_TARGET = r"No rule to make target [`'‘]test-one['’]"


def zit_passes(
    ports: LandingPorts, team: Team, folder: Path, zone: str, *, failed: list[str] | None = None, slow: bool = True,
    files: list[str] | None = None, refused: list[str] | None = None, selection_errors: list[str] | None = None,
) -> bool:
    """Run the supplied files for a base comparison, otherwise the zone's integration steps.
    Orc's unowned roots exclude validation folders. Each lack (_could_not_start) fails with `base leg could not start`
    when files are supplied, otherwise `could not start`. failed receives ids only if every failed step names tests."""
    if files is not None:
        steps = file_test_steps(ports, team, zone, "post", files)
    else:
        steps = zone_zit_steps(ports, team, folder, zone)
    if not steps:
        return selected_nothing(ports, team, folder, zone, selection_errors)
    label = "base leg could not start" if files is not None else "could not start"
    lacks = _could_not_start(ports, team, folder)
    for line in lacks:
        print(f"zit {zone}: {label}: {line}")
    return not lacks and _run_and_report(ports, team, folder, zone, steps, label=label, failed=failed, slow=slow,
                                         refused=refused, selection_errors=selection_errors)


def _run_and_report(
    ports: LandingPorts, team: Team, folder: Path, zone: str, steps: list, *,
    label: str, selection_errors: list[str] | None, failed: list[str] | None = None, slow: bool = True,
    refused: list[str] | None = None,
) -> bool:
    """Print steps and records, optionally flag slow tests, and report missing test targets with the zone or base leg label.
    Passed steps with only NO TESTS records select nothing. On failure, failed receives ids only when
    each failed step has at least one FAIL record and every such record names tests."""
    start = ports.clock.now()
    step_results = []
    judge = no_check_judge(ports, team, lambda name: zone, lambda: ports.tree_files(team, folder), step_results.append)
    ok, lines = run_steps(ports, folder, steps, team_env(ports, team, "integration"), on_result=judge)
    if refused is not None:
        refused.extend(step["refused"] for step in step_results if step["outcome"] == "REFUSED")
    for line in lines:
        print(line)
    if slow:
        zit_slow_tests(ports, team, folder, zone, step_results)
    results, no_target = _print_records(ports, folder, start)
    for key in no_target:
        print(f"zit {zone}: {label}: no test target: the Makefile in {folder} has no test-one ({key})")
    if no_target:
        return False
    if ok:
        return selected_nothing(ports, team, folder, zone, selection_errors) if set(results) == {"NO TESTS"} else True
    if failed is not None:
        failed.extend(failed_ids(ports, folder, step_results))
    return False


def selected_nothing(
    ports: LandingPorts, team: Team, folder: Path, zone: str, selection_errors: list[str] | None = None,
) -> bool:
    """Report the first unselected integration test here unless the command collects the cause."""
    cause = selected_nothing_cause(ports, team, folder, zone)
    if cause is None:
        return True
    if selection_errors is None:
        print(f"zit {zone}: FAIL: {cause}")
    else:
        selection_errors.append(cause)
    return False


def _could_not_start(ports: LandingPorts, team: Team, folder: Path) -> list[str]:
    """What folder lacks that the run needs: the repo's Makefile when folder has none of make's names, then the root
    files (missing_root_files: globs expanded on team.repo's disk, makefiles left out) that exist in the repo and not
    in folder."""
    lacks = []
    repo_names = {entry.name for entry in children(team.repo, ports=ports)}
    folder_names = {entry.name for entry in children(folder, ports=ports)}
    repo_makefile = next((name for name in MAKEFILES if name in repo_names), None)
    if repo_makefile and not folder_names.intersection(MAKEFILES):
        lacks.append(f"no Makefile in {folder} (the repo has {repo_makefile})")
    missing = missing_root_files(ports, team, folder, skip=MAKEFILES)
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
    """Add to roots each test root at or below here, at any depth; a directory that holds an owned path is descended,
    not taken, and a taken root is not descended."""
    try:
        entries = [entry for entry in ports.files.glob(here, '*') if ports.files.is_dir(entry)]
    except OSError:
        return
    for entry in entries:
        d = f"{rel}/{entry.name}" if rel else entry.name
        if entry.name.startswith(".") or is_build_output(ports.git_index, str(folder), d):
            continue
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
    ports: LandingPorts, folder: Path, start: float
) -> tuple[list[str | None], list[str]]:
    """Print each test record in folder written at or after start, by key: `    no tests` for a NO TESTS record, its
    reason (the REFUSED: line) for a REFUSED record, else
    its log's lines from zit_log_lines (plain summaries, then each failing file of a FAIL), or, when the log is missing,
    its counts and then a `failing: <file>` line for each of its failing_files. A record that is not JSON is skipped.
    Return results and keys missing a test-one target."""
    records = []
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
        if record.get("result") == "REFUSED":
            print(f"    {record['reason']}")
            continue
        failed = record.get("result") == "FAIL"
        try:
            text = ports.files.read_text(path.parent / record["log"])
        except OSError as exc:
            if exc.errno != ENOENT:
                raise
            text = ""
            lines = record["counts"] + [f"failing: {file}" for file in record.get("failing_files", [])]
        else:
            lines = zit_log_lines(text, failed)
        if failed and re.search(_NO_TEST_TARGET, text):
            no_target.append(record["key"])
        for line in lines:
            print(f"    {line}")
    return results, no_target


def zone_zit_steps(ports: LandingPorts, team: Team, folder: Path, zone: str) -> list[tuple[str, str]]:
    """Select G4 integration steps for a named zone or the unowned roots outside validation."""
    if zone not in team.zones:
        return zone_tests(
            ports, team, folder, zone, "post", group="integration",
            roots=[d for d in _unowned_roots(ports, team, folder) if folder_kind(f"{d}/_") != "validation"],
        )
    if not kinds_by_name(getattr(team, "m", {}).get("env", {})) or lane_rec(team, zone).get("test"):
        return zone_tests(ports, team, folder, zone, "post", group="integration")
    plan = unit_plan("integration", ports=ports)
    if ports.loose_owned_tests(Path(folder), team.zones.get(zone, []),
                               test_folders(ports, team, folder, zone, "integration"),
                               lambda path, rel: folder_kind(rel) not in ("unit", "validation")
                               and plan(path, rel)):
        return [root_run_step(team, zone, "post", ports=ports)]
    return zone_tests(ports, team, folder, zone, "post", group="integration")
