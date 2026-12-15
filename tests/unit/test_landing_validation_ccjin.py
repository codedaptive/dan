"""Jin 1 gates inspect both levels before executing either one."""
from pathlib import Path

import pytest

from dan.fakes.ccjin import Check, FakeReceiptJin
from dan.landing.validation.ccjin import ccjin_validation_runs
from dan.testing.validation import validation_inputs


@pytest.mark.parametrize("unreadable", [False, True])
def test_both_status_reads_precede_any_run_and_each_level_has_its_group(unreadable, monkeypatch):
    events = []
    tier = {"path": "/checkout/clone", "remote_env": {"EXTRA": "tier"}}

    def status(tool, level, path, clone, env):
        assert (tool, path, clone) == ("ccjin", None, Path(tier["path"]))
        assert env == {"CODETEAM_TEST_GROUP": level, "EXTRA": "tier"}
        assert not ports.receipts.calls
        events.append(level)
        return "unreadable" if unreadable and level == "validation" else True

    monkeypatch.setattr("dan.landing.validation.ccjin.team_env", lambda p, t, group: {"CODETEAM_TEST_GROUP": group})
    ports = validation_inputs(ccjin_has_checks=status)
    ports.receipts = FakeReceiptJin(ports.clock, {
        "api": Check((), bool, level="integration"),
        "release": Check((), lambda inputs: "broken" not in inputs, level="validation"),
    }, files=ports.files)
    ports.receipts.files["broken"] = "yes"
    log = ports.home / "land-check-logs/tip.log"
    ports.files.ensure_folder(log.parent)
    ports.files.write_text(log, "land-check\n")
    result = ccjin_validation_runs(ports, object(), tier, "tip", "ccjin")
    assert events == ["integration", "validation"]
    if unreadable:
        assert result == "unreadable" and not ports.receipts.calls
        assert ports.files.read_text(log) == "land-check\n"
    else:
        assert result == {"integration": 0, "validation": 1}
        assert ports.receipts.invocations == [
            (tier["path"], ["run", "--level", level], {"CODETEAM_TEST_GROUP": level, "EXTRA": "tier"}, str(log))
            for level in events
        ]
        assert ports.files.read_text(log) == "land-check\napi proven\nrelease failed\n"
