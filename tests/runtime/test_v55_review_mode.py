# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.runtime.policy import review_mode


@pytest.mark.parametrize("approval,review,expected", [
    pytest.param(None, None, "send-back", id="default-unset"),
    pytest.param(None, "fix-forward", "fix-forward", id="default-fix-forward"),
    pytest.param(None, "fold", "send-back", id="default-fold"),
    pytest.param(None, "sideways", "send-back", id="default-unknown"),
    pytest.param("kong", None, "send-back", id="kong-unset"),
    pytest.param("kong", "fix-forward", "fix-forward", id="kong-fix-forward"),
    pytest.param("kong", "fold", "send-back", id="kong-fold"),
    pytest.param("kong", "sideways", "send-back", id="kong-unknown"),
    pytest.param("scripted", None, "scripted", id="scripted-unset"),
    pytest.param("scripted", "fix-forward", "scripted", id="scripted-fix-forward"),
    pytest.param("scripted", "fold", "scripted", id="scripted-fold"),
    pytest.param("scripted", "sideways", "scripted", id="scripted-unknown"),
])
def test_review_mode(approval, review, expected):
    manifest = {}
    if approval is not None:
        manifest["land"] = {"approval": approval}
    if review is not None:
        manifest["review"] = review
    try:
        result = review_mode(SimpleNamespace(m=manifest))
    except SystemExit:
        result = "exited"
    assert result == expected
