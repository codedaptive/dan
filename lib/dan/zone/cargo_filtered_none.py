"""Whether a green cargo run executed no test that it should have run (cargo_filtered_none)."""
import re as _re
from pathlib import Path

from dan.failures.strip_colour import lane_strip_colour
from dan.paths.env_name import env_name
from dan.zone.cargo_groups import cargo_group_tests
from dan.zone.package_of import package_of

FILTERED = _re.compile(r"\b(\d+) filtered out\b")


def cargo_filtered_none(lines: list[str], environ, root: Path, scope: str | None, *, ports) -> str | None:
    """The reason a run that exited 0 is a FAIL, or None. None for a RIT run (CCDAN_RIT_SELECTOR non-blank after
    strip: its selector filtered on purpose) and for any run where a line of the whole log, colour stripped, shows a
    test ran (lane_shows_ran). N is what the cargo "test result:" lines that the shared rule reads as running no test
    (lane_ran_no_tests) filtered out in all. The group is CCDAN_TEST_GROUP, else GROUP, else unit.
    A unit run is a FAIL, `cargo ran no test: N filtered out`, when N is more than 0: a filter selected none of the
    tests cargo had. An integration or validation run is judged only when the log is cargo's (a "test result:" line);
    else None. It judges a folder: the --scope DIR's package (package_of), else the worktree root (with no scope
    too). It is a FAIL whatever N when that folder holds a .rs file that is a test file by path (is_test_file, with
    the team's test_globs) under a folder of the group (cargo_group_tests); the reason names the folder relative to
    the root ("." for it) and the file."""
    if environ.get(env_name("CODETEAM_RIT_SELECTOR"), "").strip():
        return None
    plain = [lane_strip_colour(line) for line in lines]
    if any(ports.rules.lane_shows_ran(line) for line in plain):
        return None
    filtered = sum(int(m.group(1)) for line in plain
                   if "test result:" in line and ports.rules.lane_ran_no_tests([line]) and (m := FILTERED.search(line)))
    group = environ.get(env_name("CODETEAM_TEST_GROUP"), "").strip() or environ.get("GROUP", "").strip() or "unit"
    if group == "unit":
        return f"cargo ran no test: {filtered} filtered out" if filtered else None
    if not any("test result:" in line for line in plain):
        return None
    return _group_folder_reason(filtered, group, environ, root, scope, ports=ports)


def _group_folder_reason(filtered: int, group: str, environ, root: Path, scope: str | None, *, ports) -> str | None:
    """The FAIL reason for a cargo group run that ran no test while its folder holds tests of the group, or None.
    A group run filters by group on purpose, so a folder with nothing in that group records NO TESTS; one that holds
    tests of the group and ran none missed its filter, whatever cargo filtered out."""
    rroot = ports.files.resolve(root)
    folder = (package_of(root, scope, ports=ports) if scope else None) or rroot
    if (found := cargo_group_tests(folder, group, rroot, environ, ports=ports)) is None:
        return None
    return f"cargo ran no test: {filtered} filtered out; {folder.relative_to(rroot)} has {group} tests ({found})"
