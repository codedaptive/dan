import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_integration_send_back import integration_send_back


def test_request_names_work_orders_commit_failures_and_logs_but_not_passes():
    results = [{"name": "compile good", "outcome": "PASS", "failing": [], "log": "/logs/good"},
               {"name": "tests api", "outcome": "FAIL", "failing": ["test_one", "test_two"], "log": "/logs/api"},
               {"name": "rits ui", "outcome": "FAIL", "failing": ["test_three"], "log": "/logs/ui"}]
    message = integration_send_back(["wo-a", "wo-b"], "landing-branch", "1234567890abcdef", results, [])
    for expected in ("wo-a", "wo-b", "Stage 2's integration step failed", "landing-branch", "1234567890",
                     "tests api", "test_one", "test_two", "/logs/api", "rits ui", "test_three", "/logs/ui",
                     "Nothing of it landed", "its tree is kept", "run land again"):
        assert expected in message
    assert "compile good" not in message


def test_request_does_not_claim_batch_was_rerun_alone():
    args = (["wo-a"], "integration", "1234567890abcdef", [{"name": "tests A", "outcome": "FAIL"}])
    if "frames" in inspect.signature(integration_send_back).parameters:
        message = integration_send_back(*args, [])
    else:
        message = integration_send_back(*args)
    assert "and then alone" not in message


def test_request_names_matched_frames_and_diff():
    message = integration_send_back(["wo-a"], "integration", "1234567890abcdef",
                                    [{"name": "tests A", "outcome": "FAIL"}],
                                    [["src/a.py", 12], ["src/b.py", None]])
    assert "src/a.py:12" in message
    assert "src/b.py" in message
    assert "diff" in message and "failure" in message
