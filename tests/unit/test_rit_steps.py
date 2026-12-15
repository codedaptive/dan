from pathlib import Path
import shlex

import pytest

from test_codeteam_test_zone_fakes import rit_steps_case as steps


fallback = [("rits cli (a/tests)",
             "export CODETEAM_RIT_SELECTOR=rit_; make zone-test-one DIR=a/tests CLASS=land "
             "CARGO_TEST_ARGS=rit_ SWIFT_TEST_ARGS='--filter rit_'")]


@pytest.mark.parametrize("row", [
    ("prove", {"jin_checks": {"integration": ["ignored"]}}, True,
     [("rits cli (cjin)", ["cjin", "prove", "--json"])],
     {"manifest": {"land": {"jin": 2}}, "roots": ("a/tests", "b/tests")}),
    ("ccjin", {"jin_checks": {"integration": ["r-one", "r-two"]}}, True,
     [("rits cli (ccjin)", ["ccjin", "run", "r-one", "r-two"])]),
    ("per-root", {}, False, fallback),
    ("ignores-lane-test", {"test": "A"}, False, fallback),
    ("unnarrowable", {}, "name-only", ["rits cli (no integration checks)"],
     {"template": "python3 -m pytest -q {dir}"}),
], ids=lambda row: row[0])
def test_rit_steps(row):
    case, lane, split_command, expected, *options = row
    result = steps(lane, **(options[0] if options else {}))
    if split_command == "name-only":
        result = [name for name, _ in result]
    elif split_command:
        assert len(result) == 1, case
        name, command = result[0]
        words = shlex.split(command)
        assert words, case
        result = [(name, [Path(words[0]).name, *words[1:]])]
    assert result == expected, case


def test_unnarrowable_command():
    result = steps({}, template="python3 -m pytest -q {dir}")
    assert len(result) == 1
    words = shlex.split(result[0][1])
    assert words[:2] == ["sh", "-c"]
    assert len(words) == 3
    script = words[2]
    assert "zone cli " in script
    assert "jin_checks.integration" in script
    exit_words = script.split(";")[-1].split()
    assert exit_words[0] == "exit"
    assert int(exit_words[1]) != 0
