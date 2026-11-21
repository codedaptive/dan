import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_doc_fix_reviewer import doc_fix_reviewer


@pytest.mark.parametrize("row,session,allowed,tokens", [
    pytest.param({"wo": "docfix", "stage": 3, "state": "pending", "reviewers": {"Kong": "pending"}},
                 "Kong", True, [], id="pending-reviewer"),
    pytest.param(None, None, False, ["CODETEAM_SESSION"], id="missing-session"),
    pytest.param(None, "", False, ["CODETEAM_SESSION"], id="empty-session"),
    pytest.param(None, "Kong", False, ["no pending Stage 3 review"], id="no-review"),
    pytest.param({"wo": "docfix", "stage": 2, "state": "pending", "reviewers": {"Kong": "pending"}},
                 "Kong", False, ["docfix", "no pending Stage 3 review"], id="wrong-stage"),
    pytest.param({"wo": "docfix", "stage": 3, "state": "pass", "reviewers": {"Kong": "pending"}},
                 "Kong", False, ["docfix", "no pending Stage 3 review"], id="not-pending"),
    pytest.param({"wo": "docfix", "stage": 3, "state": "pending", "reviewers": {"Kong": "pending"}},
                 "Other", False, ["Other", "docfix", "not a pending Stage 3 reviewer"], id="other-session"),
    *[pytest.param({"wo": "docfix", "stage": 3, "state": "pending", "reviewers": {"Kong": verdict}},
                   "Kong", False, ["Kong", "docfix", "not a pending Stage 3 reviewer"], id=f"responded-{verdict}")
      for verdict in ("pass", "findings")],
])
def test_doc_fix_reviewer(row, session, allowed, tokens):
    reason = doc_fix_reviewer(row, session)
    if allowed:
        assert reason is None
    else:
        assert reason is not None
        for token in tokens:
            assert token in reason
        if row is None and session == "Kong":
            assert reason.startswith("it ")
