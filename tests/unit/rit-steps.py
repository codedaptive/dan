#!/opt/homebrew/bin/python3 -u
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_rit_steps import rit_steps


def steps(lane, selector="rit_", roots=("a/tests",),
          template="make zone-test-one DIR={dir} CLASS={cls}", omit_lane_test_key=False,
          forbid_zone_tests=False):
    values = {"test": template}
    team = SimpleNamespace(c=lambda key, default=None: values.get(key, default))

    def zone_tests(*args, **kwargs):
        if forbid_zone_tests:
            raise AssertionError("zone_tests must not be called")
        return [("zit", "zit")]

    lane_key = {} if omit_lane_test_key else {"lane_test_key": lambda zone, group: f"key {zone} {group}"}
    return rit_steps(team, "/tree", "cli", selector, ["x.py"], zone_tests=zone_tests,
                     test_folders=lambda team, tree, zone, group, files: list(roots),
                     rit_roots=lambda tree, folders, selector: folders, lane_rec=lambda team, zone: lane,
                     zone_tool="zt", test_template="unused", **lane_key)


fallback = [("rits cli (a/tests)",
             "export CODETEAM_RIT_SELECTOR=rit_; make zone-test-one DIR=a/tests CLASS=land "
             "CARGO_TEST_ARGS=rit_ SWIFT_TEST_ARGS='--filter rit_'")]


@pytest.mark.parametrize("row", [
    ("ccjin", {"jin_checks": {"integration": ["r-one", "r-two"]}}, True,
     [("rits cli (ccjin)", ["ccjin", "run", "r-one", "r-two"])]),
    ("per-root", {}, False, fallback),
    ("ignores-lane-test", {"test": "A"}, False, fallback),
    ("unnarrowable", {}, False, [], {"template": "python3 -m pytest -q {dir}", "forbid_zone_tests": True}),
    ("optional-lane-key", {}, False, fallback, {"omit_lane_test_key": True}),
], ids=lambda row: row[0])
def test_rit_steps(row):
    case, lane, split_command, expected, *options = row
    result = steps(lane, **(options[0] if options else {}))
    if split_command:
        assert len(result) == 1, case
        name, command = result[0]
        words = shlex.split(command)
        assert words, case
        result = [(name, [Path(words[0]).name, *words[1:]])]
    assert result == expected, case


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
