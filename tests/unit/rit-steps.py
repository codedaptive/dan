#!/opt/homebrew/bin/python3 -u
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_rit_steps import rit_steps


def steps(lane, selector="rit_", roots=("a/tests",)):
    values = {"test": "make zone-test-one DIR={dir} CLASS={cls}"}
    team = SimpleNamespace(c=lambda key, default=None: values.get(key, default))
    return rit_steps(team, "/tree", "cli", selector, ["x.py"], zone_tests=lambda *a, **k: [("zit", "zit")],
                     test_folders=lambda team, tree, zone, group, files: list(roots),
                     rit_roots=lambda tree, folders, selector: folders, lane_rec=lambda team, zone: lane,
                     lane_test_key=lambda zone, group: f"key {zone} {group}", zone_tool="zt",
                     test_template="unused")


def test_rit_steps():
    fallback = [("rits cli (a/tests)",
                 "export CODETEAM_RIT_SELECTOR=rit_; make zone-test-one DIR=a/tests CLASS=land "
                 "CARGO_TEST_ARGS=rit_ SWIFT_TEST_ARGS='--filter rit_'")]
    rows = [
        ("ccjin", {"jin_checks": {"integration": ["r-one", "r-two"]}}, True,
         [("rits cli (ccjin)", ["ccjin", "run", "r-one", "r-two"])]),
        ("per-root", {}, False, fallback),
        ("ignores-lane-test", {"test": "A"}, False, fallback),
    ]
    for case, lane, split_command, expected in rows:
        result = steps(lane)
        if split_command:
            assert len(result) == 1, case
            name, command = result[0]
            words = shlex.split(command)
            assert words, case
            result = [(name, [Path(words[0]).name, *words[1:]])]
        assert result == expected, case


if __name__ == "__main__":
    test_rit_steps()
    print("all passed")
