from __future__ import annotations

import json
from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def path_test_owner(ports: LandingPorts, team: Team, path: str) -> str | None:
    """The zone the team's test owner map gives the test at path (mapped_test_owner), "orc" on a tie, or None.

    The map is asked with the path's file stem ("test_x" for tests/test_x.py), or with the path as given when the stem
    has a "." (lab/check.test.ts), so mapped_test_owner's dotted-name rule cannot match the stem's last part."""
    stem = Path(path).stem
    return mapped_test_owner(ports, team, path if "." in stem else stem)


def mapped_test_owner(ports: LandingPorts, team: Team, name: str) -> str | None:
    """The zone the team's test owner map gives the test name, or None.

    The map is the JSON file the manifest's test_owners names, relative to the repo: {"lanes": {"<zone>": ["<test
    name>", ...]}}. Unset or empty: None, and nothing is read. A zone's list matches when it holds name, or, for a
    dotted module name (is_module_name, with a "."), its last dot-separated part (tests.test_x matches "test_x"). Of
    the team's zones whose list matches, one is the owner, two or more give "orc", none gives None; zones the team
    does not have are ignored. A map that cannot be read, is not JSON or has the wrong shape gives None and one
    stderr line naming it, so the caller takes its next rule."""
    if not (value := team.c("test_owners", None)):
        return None
    try:
        lanes = _lanes(json.loads(ports.files.read_text((team.repo / value))))
    except (OSError, TypeError, ValueError) as error:  # TypeError: a test_owners that is not a path string
        ports.error(f"test_owners {value}: {error}; the caller takes its next rule")
        return None
    forms = {name, name.rsplit(".", 1)[-1]} if "." in name and is_module_name(name) else {name}
    owners = [zone for zone in team.zones if not forms.isdisjoint(lanes.get(zone, []))]
    if len(owners) > 1:
        return "orc"
    return owners[0] if owners else None


def _lanes(data: object) -> dict[str, list[str]]:
    """The map's lanes, checked: an object of zone to a list of test names; ValueError otherwise."""
    lanes = data.get("lanes") if isinstance(data, dict) else None
    if not isinstance(lanes, dict):
        raise ValueError('not an object with a "lanes" object')
    for zone, tests in lanes.items():
        if not isinstance(tests, list) or not all(isinstance(test, str) for test in tests):
            raise ValueError(f'lane "{zone}" is not a list of test names')
    return lanes


# File extensions a validation test's name can end in: a name ending in one is a file, never a dotted Python module
# name, so check.test.ts is not read as check/test/ts.py.
_FILE_EXTENSIONS = frozenset(
    {
        "py",
        "pyi",
        "ts",
        "tsx",
        "js",
        "jsx",
        "mjs",
        "cjs",
        "swift",
        "rs",
        "sh",
        "bash",
        "zsh",
        "go",
        "rb",
        "java",
        "kt",
        "kts",
        "c",
        "h",
        "cc",
        "cpp",
        "hpp",
        "m",
        "mm",
        "cs",
        "php",
        "json",
        "toml",
        "yaml",
        "yml",
        "md",
        "txt",
    }
)


def is_module_name(name: str) -> bool:
    """Whether a validation test's name is a dotted Python module name (pkg.mod.test_x, read as pkg/mod/test_x.py):
    every dot-separated part is a Python identifier and the last part is not a file extension (Orc ruling #6998). A
    path (any "/") or a file name such as check.test.ts is not."""
    parts = name.split(".")
    return all(part.isidentifier() for part in parts) and parts[-1] not in _FILE_EXTENSIONS
