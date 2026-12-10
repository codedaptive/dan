"""Exercise cmd_send_back's round history and existing-record refusal through the real record check and save, with
tests/unit/land-v55-send-back.py's fixture."""
import importlib
import json
import os
import sys
from pathlib import Path

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)
# The unit tests' fixture, args and approval, on their module's cl; their file's autouse fake of sent_back_record is
# not taken here, so these tests reach the real one.
UNIT_TESTS = Path(__file__).resolve().parents[3] / "tests/unit/land-v55-send-back.py"
unit_tests = setup.load_entry("send_back_unit_tests", UNIT_TESTS, run=None)
cl, unit, args, approval = unit_tests.cl, unit_tests.unit, unit_tests.args, unit_tests.approval


def test_second_send_back_preserves_first_round(unit):
    approval(unit.team)
    cl.cmd_send_back(unit.team, args())
    unit.resolve.return_value = ("fullchange", "secondcommit")
    cl.now.return_value = "second-time"
    cl.cmd_send_back(unit.team, args([["c.py:7", "3", "Reason: code-wrong Kind: logic. third"]], commit="secondcommit"))
    path = unit.team.dir / "sent-back" / "fullchange.json"
    assert json.loads(path.read_text()) == {
        "change_id": "fullchange", "commit_id": "secondcommit", "zone": "app",
        "findings": [{"where": "c.py:7", "severity": 3, "what": "Reason: code-wrong Kind: logic. third", "kind": "logic"}],
        "time": "second-time", "previous_approval": None,
        "earlier": [{"commit_id": "currentcommit", "zone": "app",
                     "findings": [{"where": "a.py:3", "severity": 2, "what": "boom"},
                                  {"where": "b.py:4-6", "severity": 1, "what": "x y"}],
                     "time": "review-time", "previous_approval": "oldapproval"}],
    }


def test_third_send_back_appends_rounds_oldest_first(unit):
    cl.cmd_send_back(unit.team, args([["a.py:1", "1", "first"]]))
    unit.resolve.return_value = ("fullchange", "secondcommit")
    cl.now.return_value = "second-time"
    approval(unit.team, "approval-between")
    cl.cmd_send_back(unit.team, args([["b.py:2", "2", "second"]], commit="secondcommit"))
    unit.resolve.return_value = ("fullchange", "thirdcommit")
    cl.now.return_value = "third-time"
    cl.cmd_send_back(unit.team, args([["c.py:3", "3", "third"]], commit="thirdcommit"))
    path = unit.team.dir / "sent-back" / "fullchange.json"
    assert json.loads(path.read_text()) == {
        "change_id": "fullchange", "commit_id": "thirdcommit", "zone": "app",
        "findings": [{"where": "c.py:3", "severity": 3, "what": "third"}],
        "time": "third-time", "previous_approval": None,
        "earlier": [
            {"commit_id": "currentcommit", "zone": "app", "findings": [{"where": "a.py:1", "severity": 1, "what": "first"}], "time": "review-time", "previous_approval": None},
            {"commit_id": "secondcommit", "zone": "app", "findings": [{"where": "b.py:2", "severity": 2, "what": "second"}], "time": "second-time", "previous_approval": "approval-between"},
        ],
    }


@pytest.mark.parametrize("bad", [b"not json\n", b'[]\n', b'{"change_id":"fullchange","commit_id":"c","zone":"app","findings":[],"earlier":null}\n'])
def test_send_back_refuses_bad_existing_record_without_side_effects(unit, capsys, bad):
    path = unit.team.dir / "sent-back" / "fullchange.json"
    path.parent.mkdir()
    path.write_bytes(bad)
    approved = approval(unit.team)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_send_back(unit.team, args())
    assert exc.value.code == 5
    assert str(path) in capsys.readouterr().err
    assert path.read_bytes() == bad
    assert approved.exists()
    unit.save.assert_not_called()
    unit.team.notify.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
