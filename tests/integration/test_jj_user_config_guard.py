"""The exported sandbox guard joined to real child-command writes in an isolated user home."""

import os

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize(
    "event, rejected",
    [
        pytest.param("sandbox_user_config", True, id="sandbox_user_config"),
        pytest.param("sandbox_repo_registration", True, id="sandbox_repo_registration"),
        pytest.param("unrelated_repo_registration", False, id="unrelated_repo_registration"),
        pytest.param("legacy_sandbox_repo_registration", True, id="legacy_sandbox_repo_registration"),
    ],
)
def test_sandbox_guard_attributes_user_config_writes(jj_user_config_case, event, rejected):
    if rejected:
        with pytest.raises(AssertionError, match="R-27"):
            jj_user_config_case(event)
    else:
        jj_user_config_case(event)
