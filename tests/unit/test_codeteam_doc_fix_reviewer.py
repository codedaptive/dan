# codechi:test zut
import pytest

from dan.review.documents import doc_fix_reviewer


@pytest.mark.parametrize("row,session,allowed,tokens", [
    pytest.param({"wo": "docfix", "stage": 3, "state": "pending", "reviewers": {"Kong": "pending"}},
                 "Kong", True, [], id="pending-reviewer"),
    pytest.param(None, None, False, ["CODETEAM_SESSION"], id="missing-session"),
    pytest.param(None, "Kong", False, ["no pending approval review"], id="no-review"),
    pytest.param({"wo": "docfix", "stage": 2, "state": "pending", "reviewers": {"Kong": "pending"}},
                 "Kong", False, ["docfix", "no pending approval review"], id="wrong-stage"),
    pytest.param({"wo": "docfix", "stage": 3, "state": "pass", "reviewers": {"Kong": "pending"}},
                 "Kong", False, ["docfix", "no pending approval review"], id="not-pending"),
    pytest.param({"wo": "docfix", "stage": 3, "state": "pending", "reviewers": {"Kong": "pending"}},
                 "Other", False, ["Other", "docfix", "not a pending approval reviewer"], id="other-session"),
    pytest.param({"wo": "docfix", "stage": 3, "state": "pending", "reviewers": {"Kong": "pass"}},
                 "Kong", False, ["Kong", "docfix", "not a pending approval reviewer"], id="responded-pass"),
])
def test_doc_fix_reviewer(row, session, allowed, tokens):
    reason = doc_fix_reviewer(row, session)
    if allowed:
        assert reason is None
    else:
        assert reason is not None
        assert "Stage " not in reason
        for token in tokens:
            assert token in reason
