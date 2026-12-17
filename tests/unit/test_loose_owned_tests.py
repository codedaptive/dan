# codechi:test zit
"""ZUT for dan.integration.loose_owned (D507): the owned test files that lie in none of a lane's test roots.
A real temp folder stands in for the tree; which file is a test is the plan's answer, faked here."""
from pathlib import Path
from types import SimpleNamespace

import pytest


from dan.integration.loose_owned import loose_owned_tests  # noqa: E402


def tree_with(shared_files, tmp_path, *files):
    for name in files:
        shared_files.ensure_folder((tmp_path / name).parent)
        shared_files.write_text((tmp_path / name), "")
    return tmp_path


def plan_by_name(path, rel):
    """The fake plan: a file runs when its name starts with land- or test_."""
    return [("script", rel)] if Path(rel).name.startswith(("land-", "test_")) else []


@pytest.mark.parametrize("files, owns, roots, expected", [
    (["tests/unit/land-a.py", "tests/unit/land-b.py", "tests/unit/own.py", "zone/tests/test_z.py"],
     ["zone", "tests/unit/land-*.py", "docs"], ["zone"], ["tests/unit/land-a.py", "tests/unit/land-b.py"]),
    (["zone/tests/test_z.py"], ["zone", "zone/tests/test_*.py"], ["zone"], []),
    (["bin/codeteam-land", "tests/unit/helper.py"], ["bin/codeteam-land", "tests/unit/helper.py"], [], []),
    (["lib/dan/landing/x/test_inner.py"], ["lib/dan/landing/[!s]*", "tests/unit/watchdog-*.py"], [], []),
    (["zone-extra/test_e.py"], ["zone-extra/test_e.py"], ["zone"], ["zone-extra/test_e.py"]),
    (["tests/unit/land-a.py"], ["tests/unit/land-*.py", "tests/unit/land-a.py"], [], ["tests/unit/land-a.py"]),
], ids=["glob-outside", "inside-root", "not-test", "unmatched", "folder-not-prefix", "deduplicated"])
def test_loose_owned_tests(shared_files, tmp_path, files, owns, roots, expected):
    assert loose_owned_tests(tree_with(shared_files, tmp_path, *files), owns, roots, plan_by_name, ports=SimpleNamespace(files=shared_files)) == expected


def test_the_plan_gets_the_absolute_path_and_the_relative_name(shared_files, tmp_path):
    tree = tree_with(shared_files, tmp_path, "tests/unit/land-a.py")
    seen = []
    loose_owned_tests(tree, ["tests/unit/land-a.py"], [], lambda path, rel: seen.append((path, rel)) or [], ports=SimpleNamespace(files=shared_files))
    assert seen == [(tmp_path / "tests/unit/land-a.py", "tests/unit/land-a.py")]
