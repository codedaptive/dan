# codechi:test zut
import pytest

from dan.buildq.runner.job_env_keep import job_env_keep
from dan.paths.env_name import env_name


@pytest.mark.parametrize("env, kept, dropped, patterns", [
    pytest.param({"ANTHROPIC_AUTH_TOKEN": "a"}, {}, ["ANTHROPIC_AUTH_TOKEN"], {}, id="auth-token"),
    pytest.param({"AA_API_KEY": "b"}, {}, ["AA_API_KEY"], {}, id="key"),
    pytest.param({"MOOT_VM_PASS": "c"}, {}, ["MOOT_VM_PASS"], {}, id="pass"),
    pytest.param({"CARGO_REGISTRY_TOKEN": "d"}, {}, ["CARGO_REGISTRY_TOKEN"], {}, id="token"),
    pytest.param({"AWS_SECRET_ACCESS_KEY": "e"}, {}, ["AWS_SECRET_ACCESS_KEY"], {}, id="secret"),
    pytest.param({"NPM_CREDENTIALS": "f"}, {}, ["NPM_CREDENTIALS"], {}, id="cred"),
    pytest.param({"SESSION_COOKIE": "g"}, {}, ["SESSION_COOKIE"], {}, id="cookie"),
    pytest.param({"SENTRY_DSN": "h"}, {}, ["SENTRY_DSN"], {}, id="dsn"),
    pytest.param({"github_token": "i"}, {}, ["github_token"], {}, id="lowercase"),
    pytest.param({"My_Api_Key": "j"}, {}, ["My_Api_Key"], {}, id="mixed-case"),
    pytest.param({"ZONE_KEY_DIRS": "dirs"}, {"ZONE_KEY_DIRS": "dirs"}, [], {}, id="zone-key-dirs"),
    pytest.param({"ZONE_TEST_KEY_VARS": "vars"}, {"ZONE_TEST_KEY_VARS": "vars"}, [], {}, id="zone-test-key-vars"),
    pytest.param({"SSH_AUTH_SOCK": "sock"}, {"SSH_AUTH_SOCK": "sock"}, [], {}, id="ssh-auth-sock"),
    pytest.param({"GIT_AUTHOR_NAME": "name"}, {"GIT_AUTHOR_NAME": "name"}, [], {}, id="git-author"),
    pytest.param({"GIT_COMMITTER_EMAIL": "email"}, {"GIT_COMMITTER_EMAIL": "email"}, [], {}, id="git-committer"),
    pytest.param({"GIT_CONFIG_KEY_0": "config"}, {}, [], {}, id="git-config-key"),
    pytest.param({"ZONE_KEY_DIRS_EXTRA": "x"}, {}, ["ZONE_KEY_DIRS_EXTRA"], {}, id="exact-exemption"),
    pytest.param({"GIT_AUTHOR_SECRET": "x"}, {"GIT_AUTHOR_SECRET": "x"}, [], {}, id="author-prefix-exemption"),
    pytest.param({"GIT_COMMITTER_TOKEN": "x"}, {"GIT_COMMITTER_TOKEN": "x"}, [], {}, id="committer-prefix-exemption"),
    pytest.param({"GIT_CONFIG_KEY_SECRET": "x"}, {}, [], {}, id="config-prefix-dropped"),
    pytest.param({"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "X_KEYCHAIN_LIVE": "1", "MOOT_LIVE": "2"},
                 {"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "MOOT_LIVE": "2"},
                 ["X_KEYCHAIN_LIVE"], {}, id="listed-deny-word"),
    pytest.param({"X_KEYCHAIN_LIVE": "1"}, {}, ["X_KEYCHAIN_LIVE"], {}, id="unlisted-deny-word"),
    pytest.param({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraheader",
                  "GIT_CONFIG_VALUE_0": "Authorization: Bearer x"}, {}, [], {}, id="git-config-injected"),
    pytest.param({"GIT_CONFIG_PARAMETERS": "'http.extraheader=Authorization: Bearer x'"}, {}, [], {},
                 id="git-config-parameters"),
    pytest.param({"GIT_CONFIG_GLOBAL": "/tmp/gitconfig", "GIT_CONFIG_NOSYSTEM": "1"},
                 {"GIT_CONFIG_GLOBAL": "/tmp/gitconfig", "GIT_CONFIG_NOSYSTEM": "1"}, [], {}, id="git-config-controls"),
    pytest.param({"ZONE_TEST_KEY_VARS": "GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0 GIT_CONFIG_PARAMETERS",
                  "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraheader",
                  "GIT_CONFIG_VALUE_0": "Authorization: Bearer x", "GIT_CONFIG_PARAMETERS": "'header=x'"},
                 {"ZONE_TEST_KEY_VARS": "GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0 GIT_CONFIG_PARAMETERS"},
                 [], {}, id="git-config-always-dropped"),
    pytest.param({"PATH": "/bin", "HOME": "/home", env_name("CODETEAM_MANIFEST"): "team.toml",
                  env_name("CODETEAM_HANG_WINDOW"): "30", env_name("CODETEAM_LANDING"): "yes", "CARGO_TARGET_DIR": "target"},
                 {"PATH": "/bin", "HOME": "/home", env_name("CODETEAM_MANIFEST"): "team.toml",
                  env_name("CODETEAM_HANG_WINDOW"): "30", env_name("CODETEAM_LANDING"): "yes", "CARGO_TARGET_DIR": "target"},
                 [], {}, id="ordinary-names"),
    pytest.param({"PATH": "/bin"}, {"PATH": "/bin"}, [], {}, id="path"),
    pytest.param({"GH_PAT": "a"}, {}, ["GH_PAT"], {}, id="pat"),
    pytest.param({"X_AUTHOR": "a"}, {"X_AUTHOR": "a"}, [], {}, id="author-part"),
    pytest.param({"PASSWORD": "a"}, {}, ["PASSWORD"], {}, id="password"),
    pytest.param({"APIKEY": "a"}, {}, ["APIKEY"], {}, id="apikey"),
    pytest.param({"TOKENS": "a"}, {}, ["TOKENS"], {}, id="tokens"),
    pytest.param({"CREDENTIALS": "a"}, {}, ["CREDENTIALS"], {}, id="credentials"),
    pytest.param({"PATCH": "a"}, {"PATCH": "a"}, [], {}, id="patch"),
    pytest.param({"HTTP_AUTHORIZATION": "a"}, {}, ["HTTP_AUTHORIZATION"], {}, id="http-authorization"),
    pytest.param({"DBPASSWORD": "a"}, {}, ["DBPASSWORD"], {}, id="dbpassword"),
    pytest.param({"APIKEYS": "a"}, {}, ["APIKEYS"], {}, id="apikeys"),
    pytest.param({"OAUTH_CLIENT": "a"}, {}, ["OAUTH_CLIENT"], {}, id="oauth-client"),
    pytest.param({"X_AUTHORS": "a"}, {"X_AUTHORS": "a"}, [], {}, id="authors-part"),
    pytest.param({"XPATTERN": "a"}, {"XPATTERN": "a"}, [], {}, id="xpattern"),
    pytest.param({"XSIGY": "a"}, {}, ["XSIGY"], {"affixes": ("SIG",)}, id="extra-affix-midword"),
    pytest.param({"SIGNATURE_X": "a", "AA_TOKEN": "b"}, {}, ["AA_TOKEN", "SIGNATURE_X"],
                 {"affixes": ("SIG",)}, id="extra-affix"),
    pytest.param({"X_BEARER": "a", "X_BEARERS": "b"}, {"X_BEARERS": "b"}, ["X_BEARER"],
                 {"parts": ("BEARER",)}, id="extra-part"),
])
def test_job_env_keep(env, kept, dropped, patterns):
    original = env.copy()
    result = job_env_keep(env, **patterns)
    assert result == (kept, dropped)
    assert result[0] is not env
    assert env == original
