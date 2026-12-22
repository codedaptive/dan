# codechi:test zut
import pytest

from dan.buildq.runner.job_env_keep import job_env_keep


@pytest.mark.parametrize("env, expected", [
    pytest.param({"ANTHROPIC_AUTH_TOKEN": "a"}, {}, id="auth-token"),
    pytest.param({"AA_API_KEY": "b"}, {}, id="key"),
    pytest.param({"MOOT_VM_PASS": "c"}, {}, id="pass"),
    pytest.param({"CARGO_REGISTRY_TOKEN": "d"}, {}, id="token"),
    pytest.param({"AWS_SECRET_ACCESS_KEY": "e"}, {}, id="secret"),
    pytest.param({"NPM_CREDENTIALS": "f"}, {}, id="cred"),
    pytest.param({"SESSION_COOKIE": "g"}, {}, id="cookie"),
    pytest.param({"SENTRY_DSN": "h"}, {}, id="dsn"),
    pytest.param({"github_token": "i"}, {}, id="lowercase"),
    pytest.param({"My_Api_Key": "j"}, {}, id="mixed-case"),
    pytest.param({"ZONE_KEY_DIRS": "dirs"}, {"ZONE_KEY_DIRS": "dirs"}, id="zone-key-dirs"),
    pytest.param({"ZONE_TEST_KEY_VARS": "vars"}, {"ZONE_TEST_KEY_VARS": "vars"}, id="zone-test-key-vars"),
    pytest.param({"SSH_AUTH_SOCK": "sock"}, {"SSH_AUTH_SOCK": "sock"}, id="ssh-auth-sock"),
    pytest.param({"GIT_AUTHOR_NAME": "name"}, {"GIT_AUTHOR_NAME": "name"}, id="git-author"),
    pytest.param({"GIT_COMMITTER_EMAIL": "email"}, {"GIT_COMMITTER_EMAIL": "email"}, id="git-committer"),
    pytest.param({"GIT_CONFIG_KEY_0": "config"}, {}, id="git-config-key"),
    pytest.param({"ZONE_KEY_DIRS_EXTRA": "x"}, {}, id="exact-exemption"),
    pytest.param({"GIT_AUTHOR_SECRET": "x"}, {"GIT_AUTHOR_SECRET": "x"}, id="author-prefix-exemption"),
    pytest.param({"GIT_COMMITTER_TOKEN": "x"}, {"GIT_COMMITTER_TOKEN": "x"}, id="committer-prefix-exemption"),
    pytest.param({"GIT_CONFIG_KEY_SECRET": "x"}, {}, id="config-prefix-exemption"),
    pytest.param({"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "X_KEYCHAIN_LIVE": "1", "MOOT_LIVE": "2"},
                 {"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "X_KEYCHAIN_LIVE": "1", "MOOT_LIVE": "2"},
                 id="listed-deny-word"),
    pytest.param({"X_KEYCHAIN_LIVE": "1"}, {}, id="unlisted-deny-word"),
    pytest.param({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraheader",
                  "GIT_CONFIG_VALUE_0": "Authorization: Bearer x"}, {}, id="git-config-injected"),
    pytest.param({"GIT_CONFIG_PARAMETERS": "'http.extraheader=Authorization: Bearer x'"}, {},
                 id="git-config-parameters"),
    pytest.param({"GIT_CONFIG_GLOBAL": "/tmp/gitconfig", "GIT_CONFIG_NOSYSTEM": "1"},
                 {"GIT_CONFIG_GLOBAL": "/tmp/gitconfig", "GIT_CONFIG_NOSYSTEM": "1"}, id="git-config-controls"),
    pytest.param({"ZONE_TEST_KEY_VARS": "GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0 GIT_CONFIG_PARAMETERS",
                  "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraheader",
                  "GIT_CONFIG_VALUE_0": "Authorization: Bearer x", "GIT_CONFIG_PARAMETERS": "'header=x'"},
                 {"ZONE_TEST_KEY_VARS": "GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0 GIT_CONFIG_PARAMETERS"},
                 id="git-config-always-dropped"),
    pytest.param({"PATH": "/bin", "HOME": "/home", "CODETEAM_MANIFEST": "team.toml",
                  "CODETEAM_HANG_WINDOW": "30", "CODETEAM_LANDING": "yes", "CARGO_TARGET_DIR": "target"},
                 {"PATH": "/bin", "HOME": "/home", "CODETEAM_MANIFEST": "team.toml",
                  "CODETEAM_HANG_WINDOW": "30", "CODETEAM_LANDING": "yes", "CARGO_TARGET_DIR": "target"},
                 id="ordinary-names"),
])
def test_job_env_keep(env, expected):
    original = env.copy()
    result = job_env_keep(env)
    assert result == expected
    assert result is not env
    assert env == original
