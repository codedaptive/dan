# codechi:test zit
import json
from dataclasses import replace

import pytest

from dan.adapters.files import LocalFiles
from dan.buildq.queue import store_job
from dan.testing.buildq import job


@pytest.mark.parametrize("env, expected", [
    pytest.param(
        {"ANTHROPIC_AUTH_TOKEN": "token", "AA_API_KEY": "key", "MOOT_VM_PASS": "pass",
         "PATH": "/bin", "ZONE_KEY_DIRS": "dirs", "SSH_AUTH_SOCK": "sock", "GIT_AUTHOR_NAME": "name"},
        {"PATH": "/bin", "ZONE_KEY_DIRS": "dirs", "SSH_AUTH_SOCK": "sock", "GIT_AUTHOR_NAME": "name"},
        id="unlisted-secrets",
    ),
    pytest.param(
        {"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "X_KEYCHAIN_LIVE": "1",
         "MOOT_LIVE": "2", "AA_API_KEY": "secret"},
        {"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "X_KEYCHAIN_LIVE": "1", "MOOT_LIVE": "2"},
        id="listed-deny-word",
    ),
])
def test_store_job_keeps_no_secret_names(ports, tmp_path, env, expected):
    ports = replace(ports, files=LocalFiles())
    value = job("T", env=env.copy())
    store_job(ports, tmp_path, "T", value)
    assert value["env"] == env
    assert json.loads((tmp_path / "T.json").read_text())["env"] == expected
