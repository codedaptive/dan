"""Pin codeteam-continue's identity check: "continue" is typed into the idle, errored agent only when herdr's pid and
birth token equal the identity its team's state recorded. Otherwise (mismatch, no recorded identity, no team session
for the agent, or a herdr error) nothing is typed, the log and the agent's continue-state.json entry name the unknown
owner, and no nudge is recorded. A match also clears an unknown owner recorded earlier."""
import json

import pytest


IDENTITY = {"pid": 4242, "birth": "1765000000.000001"}


@pytest.mark.parametrize("record,identity,error,has_session,expected", [
    pytest.param({"identity": IDENTITY}, IDENTITY, False, True, None, id="match"),
    pytest.param({"identity": IDENTITY}, {"pid": 5151, "birth": "1765000000.000001"},
                 False, True, "unknown owner: 5151", id="pid-mismatch"),
    pytest.param({"identity": IDENTITY}, {"pid": 4242, "birth": "1765000000.000002"},
                 False, True, "unknown owner: 4242", id="birth-mismatch"),
    pytest.param({}, IDENTITY, False, True, "unknown owner: 4242", id="no-identity"),
    pytest.param({"identity": IDENTITY}, IDENTITY, False, False, "unknown owner: ?", id="no-session"),
    pytest.param({"identity": IDENTITY}, None, True, True, "unknown owner: ?", id="herdr-error"),
])
def test_continue_owner_check(continue_run, record, identity, error, has_session, expected):
    herdr, state, log = continue_run(record, identity, error, has_session)
    entry = state.get("t1-lane", {})
    if expected is None:
        herdr.agent_prompt.assert_called_once_with("t1-lane", "continue")
        herdr.agent_identity.assert_called_once_with("t1-lane")
        assert "unknown_owner" not in entry
    else:
        herdr.agent_prompt.assert_not_called()
        assert any("t1-lane" in line and expected in line for line in log.splitlines())
        if error:
            assert "identity unavailable" in log
        assert entry.get("unknown_owner") == expected
        assert entry.get("nudged_at_completion") is None and not entry.get("times")


def test_continue_owner_match_clears_unknown_owner(tmp_path, continue_run):
    state_file = tmp_path / "run" / "continue-state.json"
    state_file.parent.mkdir(parents=True)
    state_file.write_text(json.dumps({"t1-lane": {
        "nudged_at_completion": None, "times": [], "unknown_owner": "unknown owner: 5151",
    }}))

    herdr, state, _ = continue_run({"identity": IDENTITY}, IDENTITY)
    herdr.agent_prompt.assert_called_once_with("t1-lane", "continue")
    entry = state["t1-lane"]
    assert "unknown_owner" not in entry
    assert entry["nudged_at_completion"] == 1
    assert len(entry["times"]) == 1
