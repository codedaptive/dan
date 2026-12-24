# codechi:test zut
import pytest

from dan.model.job_child_env import job_child_env


@pytest.mark.parametrize("job,runner_env,expected_env,expected_missing,original_env", [
    pytest.param(
        {"env": {"KEEP": "job", "TOKEN": "old"}, "env_dropped": ["TOKEN", "KEY"]},
        {"TOKEN": "new", "KEY": "secret", "OTHER": "ignored"},
        {"KEEP": "job", "TOKEN": "new", "KEY": "secret"},
        [],
        {"KEEP": "job", "TOKEN": "old"},
        id="refills-dropped-and-preserves-input",
    ),
    pytest.param(
        {"env": {"KEEP": "job"}, "env_dropped": ["ZED", "ALPHA"]},
        {},
        {"KEEP": "job"},
        ["ALPHA", "ZED"],
        {"KEEP": "job"},
        id="missing-names-sorted",
    ),
    pytest.param(
        {"env": {"KEEP": "job"}},
        {"KEEP": "runner"},
        {"KEEP": "job"},
        [],
        {"KEEP": "job"},
        id="no-dropped-key",
    ),
])
def test_job_child_env(job, runner_env, expected_env, expected_missing, original_env):
    env, missing = job_child_env(job, runner_env)
    assert env == expected_env
    assert missing == expected_missing
    assert job["env"] == original_env
    assert env is not job["env"]
