# codechi:test zut
import pytest

from dan.failures.integration import integration_send_back


@pytest.mark.parametrize("wos,landing,commit,results,frames,present,absent", [
    pytest.param(["wo-a", "wo-b"], "landing-branch", "1234567890abcdef", [
        {"name": "compile good", "outcome": "PASS", "failing": [], "log": "/logs/good"},
        {"name": "tests api", "outcome": "FAIL", "failing": ["test_one", "test_two"], "log": "/logs/api"},
        {"name": "rits ui", "outcome": "FAIL", "failing": ["test_three"], "log": "/logs/ui"}], [],
        ["wo-a", "wo-b", "landing-branch", "1234567890", "tests api", "test_one", "test_two", "/logs/api",
         "rits ui", "test_three", "/logs/ui", "Nothing of it landed", "run land again"], ["compile good"], id="failure-details"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [
        {"name": "tests api", "outcome": "FAIL", "failing": ["test_one", "test_two"],
         "callees_incomplete": ["test_one", "test_two"], "log": "/logs/api"},
        {"name": "rits ui", "outcome": "FAIL", "failing": ["test_three"], "log": "/logs/ui"}], [],
        ["test_one", "test_two", "test_three", "rits ui"], [], id="incomplete-callees"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [{"name": "tests A", "outcome": "FAIL"}],
                 [], ["the combined integration tests failed at queue-run"], ["Stage 2"], id="combined-integration-label"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [{"name": "tests A", "outcome": "FAIL"}],
                 [["src/a.py", 12], ["src/b.py", None]], ["src/a.py:12", "src/b.py", "diff", "failure"], [], id="frames"),
    pytest.param(["wo-a"], "integration", "1234567890abcdef", [
        {"name": "tests skip", "outcome": "SKIPPED", "log": "/logs/skip"},
        {"name": "tests api", "outcome": "FAIL", "log": "/logs/api"}], [],
        ["tests api (fail)", "/logs/api"], ["tests skip", "skipped", "/logs/skip"], id="skipped-not-listed"),
])
def test_integration_send_back(wos, landing, commit, results, frames, present, absent):
    message = integration_send_back(wos, landing, commit, results, frames)
    for token in present:
        assert token in message
    for token in absent:
        assert token not in message
    if any(row.get("callees_incomplete") for row in results):
        first_step, second_step = message.split("rits ui", 1)
        for token in ("CodeGraph", "incomplete for test_one, test_two"):
            assert token in first_step
        assert message.count("incomplete") == 1
        assert "incomplete" not in second_step
        assert "test_three" in second_step
