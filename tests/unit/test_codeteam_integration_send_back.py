import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_integration_send_back import integration_send_back


@pytest.mark.parametrize("wos,landing,commit,results,frames,present,absent", [
    pytest.param(["wo-a", "wo-b"], "landing-branch", "1234567890abcdef", [
        {"name": "compile good", "outcome": "PASS", "failing": [], "log": "/logs/good"},
        {"name": "tests api", "outcome": "FAIL", "failing": ["test_one", "test_two"], "log": "/logs/api"},
        {"name": "rits ui", "outcome": "FAIL", "failing": ["test_three"], "log": "/logs/ui"}], [],
        ["wo-a", "wo-b", "landing-branch", "1234567890", "tests api", "test_one", "test_two", "/logs/api",
         "rits ui", "test_three", "/logs/ui", "Stage 2's integration step failed", "Nothing of it landed",
         "its tree is kept", "run land again"], ["compile good"], id="failure-details"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [{"name": "tests A", "outcome": "FAIL"}], [],
                 [], ["and then alone"], id="not-rerun-alone"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [
        {"name": "tests api", "outcome": "FAIL", "failing": ["test_one", "test_two"],
         "callees_incomplete": ["test_one", "test_two"], "log": "/logs/api"},
        {"name": "rits ui", "outcome": "FAIL", "failing": ["test_three"], "log": "/logs/ui"}], [],
        ["test_one", "test_two", "test_three", "rits ui"], [], id="incomplete-callees"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [
        {"name": "tests A", "outcome": "FAIL", "failing": ["test_bad"], "log": "/logs/fail"}], [["src/a.py", 12]],
        ["wo-a", "integration", "1234567890", "src/a.py:12", "tests A", "test_bad", "/logs/fail",
         "did not land", "out of the queue", "its tree is kept", "run land again"], [],
        id="failure-with-frame"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [{"name": "tests A", "outcome": "FAIL"}],
                 [["src/a.py", 12], ["src/b.py", None]], ["src/a.py:12", "src/b.py", "diff", "failure"], [], id="frames"),
])
def test_integration_send_back(wos, landing, commit, results, frames, present, absent):
    message = integration_send_back(wos, landing, commit, results, frames)
    for token in present:
        assert token in message
    for token in absent:
        assert token not in message
    if any(row.get("callees_incomplete") for row in results):
        first_step, second_step = message.split("rits ui", 1)
        assert "CodeGraph's callees were incomplete for test_one, test_two; matched on the stack alone" in first_step
        assert message.count("CodeGraph's callees were incomplete") == 1
        assert "CodeGraph's callees were incomplete" not in second_step
        assert "test_three" in second_step
