"""ZUT for share/codeteam_loose_owned_tests.py (D507): the owned test files that lie in none of a lane's test roots.
A real temp folder stands in for the tree; which file is a test is the plan's answer, faked here."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))

from codeteam_loose_owned_tests import loose_owned_tests  # noqa: E402


def tree_with(tmp_path, *files):
    for name in files:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("")
    return tmp_path


def plan_by_name(path, rel):
    """The fake plan: a file runs when its name starts with land- or test_."""
    return [("script", rel)] if Path(rel).name.startswith(("land-", "test_")) else []


@pytest.mark.parametrize("files, owns, roots, expected", [
    (["tests/unit/land-a.py", "tests/unit/land-b.py", "tests/unit/own.py", "zone/tests/test_z.py"],
     ["zone", "tests/unit/land-*.py", "docs"], ["zone"], ["tests/unit/land-a.py", "tests/unit/land-b.py"]),
    (["zone/tests/test_z.py"], ["zone", "zone/tests/test_*.py"], ["zone"], []),
    (["bin/codeteam-land", "tests/unit/helper.py"], ["bin/codeteam-land", "tests/unit/helper.py"], [], []),
    (["bin/land_v55/x/test_inner.py"], ["bin/land_v55/[!s]*", "tests/unit/watchdog-*.py"], [], []),
    (["zone-extra/test_e.py"], ["zone-extra/test_e.py"], ["zone"], ["zone-extra/test_e.py"]),
    (["tests/unit/land-a.py"], ["tests/unit/land-*.py", "tests/unit/land-a.py"], [], ["tests/unit/land-a.py"]),
], ids=["glob-outside", "inside-root", "not-test", "unmatched", "folder-not-prefix", "deduplicated"])
def test_loose_owned_tests(tmp_path, files, owns, roots, expected):
    assert loose_owned_tests(tree_with(tmp_path, *files), owns, roots, plan_by_name) == expected


def test_the_plan_gets_the_absolute_path_and_the_relative_name(tmp_path):
    tree = tree_with(tmp_path, "tests/unit/land-a.py")
    seen = []
    loose_owned_tests(tree, ["tests/unit/land-a.py"], [], lambda path, rel: seen.append((path, rel)) or [])
    assert seen == [(tmp_path / "tests/unit/land-a.py", "tests/unit/land-a.py")]
