import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_integration_send_back import integration_send_back


def test_request_names_work_orders_commit_failures_and_logs_but_not_passes():
    results = [{"name": "compile good", "outcome": "PASS", "failing": [], "log": "/logs/good"},
               {"name": "tests api", "outcome": "FAIL", "failing": ["test_one", "test_two"], "log": "/logs/api"},
               {"name": "rits ui", "outcome": "FAIL", "failing": ["test_three"], "log": "/logs/ui"}]
    message = integration_send_back(["wo-a", "wo-b"], "landing-branch", "1234567890abcdef", results)
    for expected in ("wo-a", "wo-b", "Stage 2's integration step failed", "landing-branch", "1234567890",
                     "tests api", "test_one", "test_two", "/logs/api", "rits ui", "test_three", "/logs/ui",
                     "Nothing of it landed", "its tree is kept", "run land again"):
        assert expected in message
    assert "compile good" not in message
