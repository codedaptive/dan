# codechi:test zut
import hashlib
from contextlib import nullcontext
from pathlib import Path

import pytest

from dan.manifest.check_codex_launch import check_codex_launch
from dan.manifest.codex_project_dirs import codex_project_dirs
from dan.model.codex_launch_refused import CodexLaunchRefused


def test_codex_project_dirs() -> None:
    dirs = codex_project_dirs(
        Path("team"), Path("repo"),
        {"orc": Path("orc-session"), "designer": Path("assistant-cwd")},
        [Path("lane-cwd")],
    )
    assert isinstance(dirs, frozenset)
    assert dirs == {"team", "repo", "assistant-cwd", "lane-cwd"}


@pytest.mark.parametrize("config_change,profile_change,policy_change,stale,reason", [
    pytest.param(b'', b'', None, False, None, id="matching-policy"),
    pytest.param(b'[marketplaces.dan-toy]\nsource = "/TEAM/toy"\n', b'', None, False, None, id="team-marketplace"),
    pytest.param(b'[features]\nmulti_agent = true\n', b'', None, False, None, id="features"),
    pytest.param(b'[agents]\nmax_threads = 4\n', b'', None, False, None, id="agents"),
    pytest.param(b'[projects."/PROJECTS/toy"]\ntrust_level = "trusted"\n', b'', None, False, None, id="external-launch-folder"),
    pytest.param(b'[projects."/TEAM/toy/design/seat"]\ntrust_level = "trusted"\n', b'', None, False, None, id="seat-folder"),
    pytest.param(b'[projects."/TEAM/toy"]\ntrust_level = "trusted"\n', b'', None, False, None, id="team-root"),
    pytest.param(b'[projects."/TEAM/toy/unrelated"]\ntrust_level = "trusted"\n', b'', None, False, "config-key", id="unrelated-root-child"),
    pytest.param(b'[marketplaces.other]\nsource = "/TEAM/other"\n', b'', None, False, "config-key", id="other-marketplace"),
    pytest.param(b'unexpected = true\n', b'', None, False, "config-key", id="unknown-config-key"),
    pytest.param(b'model_provider = "other"\n', b'', None, False, "config-provider", id="policy-provider"),
    pytest.param(b'', b'', b'base_url = "https://other.invalid/v1"\n', False, "config-provider", id="policy-base-url"),
    pytest.param(b'', b'', b'wire_api = "other"\n', False, "config-provider", id="policy-wire-api"),
    pytest.param(b'', b'', b'env_key = "OTHER_KEY"\n', False, "config-provider", id="policy-env-key"),
    pytest.param(b'', b'', b'X-Proxy-Auth = "OTHER_HEADER"\n', False, "config-provider", id="policy-header"),
    pytest.param(b'[model_providers.other]\nbase_url = "https://other.invalid"\n', b'', None, False, "config-second-provider", id="second-provider"),
    pytest.param(b'', b'model_reasoning_effort = "high"\n', None, False, None, id="matching-effort"),
    pytest.param(b'', b'model_reasoning_effort = "low"\n', None, False, "profile-key", id="different-effort"),
    pytest.param(b'', b'', None, True, "profile-flag", id="snapshot-hash-changed"),
    pytest.param(b'', b'', None, "missing", "profile-flag", id="profile-missing"),
    pytest.param(b'', b'', None, "wrong-team", "profile-flag", id="profile-wrong-team"),
    pytest.param(b'', b'', None, "wrong-seat", "profile-flag", id="profile-wrong-seat"),
    pytest.param(b'', b'', None, "absolute", "profile-flag", id="profile-absolute-path"),
    pytest.param(b'', b'', None, "relative", "profile-flag", id="profile-relative-path"),
    pytest.param(b'', b'', None, "extension", "profile-flag", id="profile-toml-extension"),
    pytest.param(b'', b'', None, "duplicate", "profile-flag", id="profile-duplicate"),
    pytest.param(b'', b'', None, "alternate", "profile-flag", id="profile-alternate"),
    pytest.param(b'', b'', None, "alternate-attached", "profile-flag", id="profile-alternate-attached"),
    pytest.param(b'', b'', None, "attached", "profile-flag", id="profile-attached"),
    pytest.param(b'', b'', None, "override", "override-flag", id="profile-override"),
    pytest.param(b'', b'', None, "missing-trust", "codex-trust-stale", id="team-trust-hash-missing"),
    pytest.param(b'', b'', None, "wrong-trust", "codex-trust-stale", id="team-trust-hash-mismatch"),
])
def test_check_codex_launch(config_change, profile_change, policy_change, stale, reason):
    profile = (profile_change + b'developer_instructions = "seat text"\n'
               b'[plugins."ccdan@dan-toy"]\nenabled = true\n')
    policy = (b'model_provider = "cliproxy_lan"\n'
              b'[model_providers.cliproxy_lan]\n'
              b'base_url = "http://proxy.invalid/v1"\n'
              b'wire_api = "responses"\n'
              b'env_key = "PROXY_KEY"\n'
              b'[model_providers.cliproxy_lan.env_http_headers]\n'
              b'X-Proxy-Auth = "PROXY_HEADER"\n')
    if config_change.startswith(b'model_provider = '):
        config = policy.replace(b'model_provider = "cliproxy_lan"\n', config_change, 1)
    else:
        config = policy + config_change if config_change.startswith(b'[') else config_change + policy
    if policy_change:
        key = policy_change.split(b' = ', 1)[0] + b' = '
        old = next(line for line in policy.splitlines(keepends=True) if line.startswith(key))
        policy = policy.replace(old, policy_change)
    checked = profile + b'\n' if stale is True else profile
    digest = hashlib.sha256(checked).hexdigest()
    stem = f'dan-toy-seat-{digest}'
    profile_args = {
        "missing": [],
        "wrong-team": ["-p", f"dan-other-seat-{digest}"],
        "wrong-seat": ["-p", f"dan-toy-other-{digest}"],
        "absolute": ["-p", f"/TEAM/toy/{stem}.toml"],
        "relative": ["-p", f"profiles/{stem}.toml"],
        "extension": ["-p", f"{stem}.toml"],
        "duplicate": ["-p", stem, "-p", stem],
        "alternate": ["--profile", stem],
        "alternate-attached": [f"--profile={stem}"],
        "attached": [f"-p{stem}"],
        "override": ["-p", stem, "-c", 'model_provider="other"'],
    }.get(stale, ["-p", stem])
    argv = ["codex", "-C", "/TEAM/toy", *profile_args, "-m", "gpt-6.3-astra"]
    trusted_hash = {"missing-trust": None, "wrong-trust": "0" * 64}.get(
        stale, "0cbcae5314557c56e57b28e180f747b18ed858897d7489bcfc7e7ab3c58c6ac6")
    with nullcontext() if reason is None else pytest.raises(CodexLaunchRefused) as caught:
        assert check_codex_launch(
            "toy", "seat", profile, config, argv, policy=policy,
            environ={"PROXY_KEY": "set", "PROXY_HEADER": "set", "OTHER_KEY": "set", "OTHER_HEADER": "set"},
            hooks_file=b'{"hooks": {}}',
            trusted_hooks_sha256=trusted_hash,
            project_dirs=frozenset({"/TEAM/toy", "/TEAM/toy/design/seat", "/PROJECTS/toy"}), effort="high",
        ) is None
    if reason is not None:
        assert caught.value.seat == "seat"
        assert caught.value.reason == reason
        if b'/TEAM/toy/unrelated' in config_change:
            assert caught.value.detail == 'projects."/TEAM/toy/unrelated"'
        if reason == "codex-trust-stale":
            assert "approval" in str(caught.value).lower()
        if stale == "missing":
            assert "-p" in caught.value.detail and stem in caught.value.detail
            assert "absolute" not in caught.value.detail and ".toml" not in caught.value.detail
