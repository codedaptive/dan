# codechi:test zut
import pytest

from dan.manifest.codex_policy import CodexPolicy
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.manifest.check_codex_launch import check_codex_launch
from dan.model.codex_launch_refused import CodexLaunchRefused


PROFILE = b'developer_instructions = "seat text"\n[plugins."ccdan@dan-toy"]\nenabled = true\n'
STEM = "dan-toy-seat-6a53b747ab0939e12fe6032e21ae94991051daa574b87ef6b724df9b2cfb2437"
HOOKS_HASH = "0cbcae5314557c56e57b28e180f747b18ed858897d7489bcfc7e7ab3c58c6ac6"
CONFIG = b'''model_provider = "cliproxy_lan"
[model_providers.cliproxy_lan]
base_url = "http://proxy.invalid/v1"
wire_api = "responses"
env_key = "PROXY_KEY"
[model_providers.cliproxy_lan.env_http_headers]
X-Proxy-Auth = "PROXY_HEADER"
[hooks.state."ccdan@dan-toy:session_start:0"]
trusted_hash = "x"
[tui]
enabled = true
'''
MARKET = b'[marketplaces.dan-toy]\nsource_type = "local"\nsource = "/TEAM/toy/team/codex"\n'
FEATURE = b'[features.multi_agent_v2]\nenabled = true\n'
AGENTS = b'[agents]\nmax_depth = 2\n'
POLICY = CodexPolicy("cliproxy_lan", {
    "base_url": "http://proxy.invalid/v1",
    "wire_api": "responses",
    "env_key": "PROXY_KEY",
    "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER"},
})
ARGV = ["/HOME/.local/bin/codex", "-C", "/WORKSPACE/toy-repo", "-p", STEM,
        "-m", "gpt-6.3-astra", "-s", "danger-full-access", "-a", "never"]


def _arguments(overrides):
    return {
        "team": "toy", "seat": "seat", "team_root": "/TEAM/toy", "profile": PROFILE, "config": CONFIG,
        "argv": ARGV, "policy": POLICY,
        "environ": {"PROXY_KEY": "placeholder", "PROXY_HEADER": "placeholder"},
        "hooks_file": b'{"hooks": {}}', "trusted_hooks_sha256": HOOKS_HASH,
    } | overrides


@pytest.mark.parametrize("team,seat,profile,expected", [
    pytest.param("toy", "seat", PROFILE, STEM, id="profile-sha256"),
])
def test_codex_profile_stem(team, seat, profile, expected):
    assert codex_profile_stem(team, seat, profile) == expected


@pytest.mark.parametrize("overrides,reason", [
    pytest.param({}, None, id="clean-launch"),
    pytest.param({"argv": ARGV[:1] + ["resume", "thread-1"] + ARGV[1:]}, None, id="clean-resume"),
    pytest.param({"profile": b'model = "x"\n' + PROFILE}, "profile-key", id="profile-routing"),
    pytest.param({"profile": b'unknown = "x"\n' + PROFILE}, "profile-key", id="profile-unknown"),
    pytest.param({"profile": PROFILE + b'[plugins."ccdan@dan-toy".x]\nenabled = true\n'}, "profile-key", id="profile-nested"),
    pytest.param({"profile": PROFILE + b'[features]\nenabled = true\n'}, "profile-key", id="profile-other-table"),
    pytest.param({"profile": PROFILE + b'[plugins."other@x"]\nenabled = true\n'}, "profile-key", id="profile-other-plugin"),
    pytest.param({"profile": PROFILE + b'extra = true\n'}, "profile-key", id="profile-plugin-extra"),
    pytest.param({"profile": PROFILE.replace(b'enabled = true', b'enabled = false')}, "profile-key", id="profile-disabled"),
    pytest.param({"profile": b'not = [toml'}, "profile-not-toml", id="profile-invalid-toml"),
    pytest.param({"config": b'model = "x"\n' + CONFIG}, "config-routing-key", id="config-model"),
    pytest.param({"config": CONFIG + b'[profiles.foo]\nmodel = "x"\n'}, "config-routing-key", id="config-profiles"),
    pytest.param({"config": b'oss_provider = "x"\n' + CONFIG}, "config-routing-key", id="config-oss-provider"),
    pytest.param({"config": CONFIG.replace(b'model_provider = "cliproxy_lan"', b'model_provider = "other"')}, "config-provider", id="config-provider-name"),
    pytest.param({"config": CONFIG.replace(b'http://proxy.invalid/v1', b'http://other.invalid/v1')}, "config-provider", id="config-provider-pinned"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"\n', b''),
                  "policy": CodexPolicy("cliproxy_lan", {"base_url": "http://proxy.invalid/v1", "wire_api": "responses",
                                                        "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER"}}),
                  "environ": {"PROXY_HEADER": "placeholder"}}, None, id="header-only-exact"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"\n', b''),
                  "policy": CodexPolicy("cliproxy_lan", {"base_url": "http://proxy.invalid/v1", "wire_api": "responses",
                                                        "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER"}}),
                  "environ": {}}, "policy-env-unset", id="header-only-env-unset"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"\n', b'')}, "config-provider", id="config-env-key-omitted"),
    pytest.param({"policy": CodexPolicy("cliproxy_lan", {"base_url": "http://proxy.invalid/v1", "wire_api": "responses",
                                                        "env_http_headers": {"X-Proxy-Auth": "PROXY_HEADER"}})}, "config-provider", id="config-env-key-added"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"', b'env_key = "OTHER_KEY"')}, "config-provider", id="config-env-key-changed"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"', b'env_key = "PROXY_KEY"\nrequires_openai_auth = false'),
                  "policy": CodexPolicy("cliproxy_lan", {**POLICY.pinned, "requires_openai_auth": False})}, None, id="config-auth-false-exact"),
    pytest.param({"policy": CodexPolicy("cliproxy_lan", {**POLICY.pinned, "requires_openai_auth": False})}, "config-provider", id="config-auth-omitted"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"', b'env_key = "PROXY_KEY"\nrequires_openai_auth = false')}, "config-provider", id="config-auth-added"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"', b'env_key = "PROXY_KEY"\nrequires_openai_auth = true'),
                  "policy": CodexPolicy("cliproxy_lan", {**POLICY.pinned, "requires_openai_auth": False})}, "config-provider", id="config-auth-changed"),
    pytest.param({"config": CONFIG.replace(b'env_key = "PROXY_KEY"', b'env_key = "PROXY_KEY"\nrequires_openai_auth = 0'),
                  "policy": CodexPolicy("cliproxy_lan", {**POLICY.pinned, "requires_openai_auth": False})}, "config-provider", id="config-auth-zero-not-false"),
    pytest.param({"config": CONFIG.replace(b'X-Proxy-Auth = "PROXY_HEADER"\n', b'')}, "config-provider", id="config-header-omitted"),
    pytest.param({"config": CONFIG.replace(b'X-Proxy-Auth = "PROXY_HEADER"', b'X-Proxy-Auth = "PROXY_HEADER"\nX-Other = "OTHER_HEADER"')}, "config-provider", id="config-header-added"),
    pytest.param({"config": CONFIG.replace(b'X-Proxy-Auth = "PROXY_HEADER"', b'X-Proxy-Auth = "OTHER_HEADER"')}, "config-provider", id="config-header-changed"),
    pytest.param({"config": CONFIG + b'[model_providers.other]\nbase_url = "x"\n'}, "config-second-provider", id="config-second-provider"),
    pytest.param({"config": CONFIG + b'[projects."/WORKSPACE/toy-repo"]\ntrust_level = "trusted"\n'}, "config-key", id="config-projects"),
    pytest.param({"approved_repo_root": "/WORKSPACE/toy-repo",
                  "config": CONFIG + b'[projects."/WORKSPACE/toy-repo"]\ntrust_level = "trusted"\n'}, None, id="config-approved-repo-root"),
    pytest.param({"approved_repo_root": "/WORKSPACE/toy-repo",
                  "config": CONFIG + b'[projects."/WORKSPACE/toy-repo"]\ntrust_level = "untrusted"\n'}, "config-key", id="config-approved-repo-untrusted"),
    pytest.param({"approved_repo_root": "/WORKSPACE/toy-repo",
                  "config": CONFIG + b'[projects."/WORKSPACE/toy-repo"]\ntrust_level = "trusted"\nextra = true\n'}, "config-key", id="config-approved-repo-extra-key"),
    pytest.param({"approved_repo_root": "/WORKSPACE/toy-repo",
                  "config": CONFIG + b'[projects."/WORKSPACE/toy-repo-other"]\ntrust_level = "trusted"\n'}, "config-key", id="config-approved-repo-sibling"),
    pytest.param({"approved_repo_root": "/WORKSPACE/toy-repo",
                  "config": CONFIG + b'[projects."/WORKSPACE/toy-repo/child"]\ntrust_level = "trusted"\n'}, "config-key", id="config-approved-repo-descendant"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy/repo"]\ntrust_level = "trusted"\n'}, None, id="config-project-inside"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy"]\ntrust_level = "trusted"\n'}, None, id="config-project-root"),
    pytest.param({"config": b'check_for_update_on_startup = false\n' + CONFIG}, None, id="config-update-disabled"),
    pytest.param({"config": CONFIG + b'[plugins."ccdan@dan-toy"]\nenabled = false\n'}, None, id="config-plugin-disabled"),
    pytest.param({"config": CONFIG + b'[mcp_servers.x]\ncommand = "x"\nargs = ["a"]\n[mcp_servers.x.env]\nKEY = "value"\n'}, None, id="config-mcp-server"),
    pytest.param({"config": CONFIG + MARKET}, None, id="config-team-market"),
    pytest.param({"config": CONFIG + FEATURE}, None, id="config-multi-agent"),
    pytest.param({"config": CONFIG + AGENTS}, None, id="config-agent-depth"),
    pytest.param({"config": CONFIG + MARKET + FEATURE + AGENTS
                  + b'[mcp_servers.x]\ncommand = "x"\n'}, None, id="config-team-with-mcp"),
    pytest.param({"config": CONFIG + MARKET.replace(b'dan-toy', b'dan-other')}, "config-key", id="market-foreign"),
    pytest.param({"config": CONFIG + MARKET + b'[marketplaces.dan-other]\nsource_type = "local"\nsource = "/TEAM/toy/team/codex"\n'}, "config-key", id="market-additional"),
    pytest.param({"config": CONFIG + MARKET.replace(b'"local"', b'"git"')}, "config-key", id="market-nonlocal"),
    pytest.param({"config": CONFIG + MARKET.replace(b'/TEAM/toy/team/codex', b'/TEAM/other/team/codex')}, "config-key", id="market-wrong-source"),
    pytest.param({"config": CONFIG + MARKET.replace(b'/TEAM/toy/team/codex', b'team/codex')}, "config-key", id="market-relative-source"),
    pytest.param({"config": CONFIG + MARKET + b'extra = true\n'}, "config-key", id="market-extra"),
    pytest.param({"config": CONFIG + MARKET + b'model = "x"\n'}, "config-key", id="market-nested-routing"),
    pytest.param({"config": CONFIG + b'[marketplaces]\nmodel = "x"\n' + MARKET}, "config-key", id="markets-nested-routing"),
    pytest.param({"config": b'marketplaces = true\n' + CONFIG}, "config-key", id="markets-not-table"),
    pytest.param({"config": CONFIG + b'[marketplaces]\ndan-toy = true\n'}, "config-key", id="market-not-table"),
    pytest.param({"config": CONFIG + b'[marketplaces.dan-toy]\nsource = "/TEAM/toy/team/codex"\n'}, "config-key", id="market-missing-type"),
    pytest.param({"config": CONFIG + b'[marketplaces.dan-toy]\nsource_type = "local"\n'}, "config-key", id="market-missing-source"),
    pytest.param({"config": CONFIG + MARKET.replace(b'"local"', b'true')}, "config-key", id="market-type-not-string"),
    pytest.param({"config": CONFIG + MARKET.replace(b'"/TEAM/toy/team/codex"', b'2')}, "config-key", id="market-source-not-string"),
    pytest.param({"config": b'features = true\n' + CONFIG}, "config-key", id="features-not-table"),
    pytest.param({"config": CONFIG + b'[features]\nmulti_agent_v2 = true\n'}, "config-key", id="multi-agent-not-table"),
    pytest.param({"config": CONFIG + b'[features.multi_agent_v2]\n'}, "config-key", id="multi-agent-missing-enabled"),
    pytest.param({"config": CONFIG + FEATURE.replace(b'true', b'false')}, "config-key", id="multi-agent-disabled"),
    pytest.param({"config": CONFIG + FEATURE.replace(b'true', b'1')}, "config-key", id="multi-agent-enabled-integer"),
    pytest.param({"config": CONFIG + FEATURE + b'extra = true\n'}, "config-key", id="multi-agent-extra"),
    pytest.param({"config": CONFIG + FEATURE + b'model = "x"\n'}, "config-key", id="multi-agent-nested-routing"),
    pytest.param({"config": CONFIG + FEATURE + b'[features.other]\nenabled = true\n'}, "config-key", id="features-extra"),
    pytest.param({"config": CONFIG + b'[features]\nmodel = "x"\n' + FEATURE}, "config-key", id="features-nested-routing"),
    pytest.param({"config": b'agents = true\n' + CONFIG}, "config-key", id="agents-not-table"),
    pytest.param({"config": CONFIG + b'[agents]\n'}, "config-key", id="agents-missing-depth"),
    pytest.param({"config": CONFIG + AGENTS.replace(b'2', b'0')}, "config-key", id="agents-zero-depth"),
    pytest.param({"config": CONFIG + AGENTS.replace(b'2', b'-1')}, "config-key", id="agents-negative-depth"),
    pytest.param({"config": CONFIG + AGENTS.replace(b'2', b'true')}, "config-key", id="agents-boolean-depth"),
    pytest.param({"config": CONFIG + AGENTS.replace(b'2', b'2.0')}, "config-key", id="agents-float-depth"),
    pytest.param({"config": CONFIG + AGENTS + b'extra = true\n'}, "config-key", id="agents-extra"),
    pytest.param({"config": CONFIG + AGENTS + b'model = "x"\n'}, "config-key", id="agents-nested-routing"),
    pytest.param({"config": b'check_for_update_on_startup = false\n' + CONFIG
                  + b'[projects."/TEAM/toy/repo"]\ntrust_level = "trusted"\n'
                  + b'[plugins."ccdan@dan-toy"]\nenabled = false\n'
                  + b'[mcp_servers.x]\ncommand = "x"\nargs = ["a"]\n[mcp_servers.x.env]\nKEY = "value"\n'}, None, id="config-all-new-entries"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy-other"]\ntrust_level = "trusted"\n'}, "config-key", id="config-project-sibling-prefix"),
    pytest.param({"config": CONFIG + b'[projects."toy/repo"]\ntrust_level = "trusted"\n'}, "config-key", id="config-project-relative"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy/../other"]\ntrust_level = "trusted"\n'}, "config-key", id="config-project-dotdot"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy/repo/"]\ntrust_level = "trusted"\n'}, "config-key", id="config-project-trailing-slash"),
    pytest.param({"team_root": "", "config": CONFIG + b'[projects."/TEAM/toy/repo"]\ntrust_level = "trusted"\n'}, "config-key", id="config-project-empty-root"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy/repo"]\ntrust_level = "trusted"\nextra = true\n'}, "config-key", id="config-project-extra"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy/repo"]\n'}, "config-key", id="config-project-trust-missing"),
    pytest.param({"config": CONFIG + b'[projects."/TEAM/toy/repo"]\ntrust_level = "untrusted"\n'}, "config-key", id="config-project-untrusted"),
    pytest.param({"config": b'check_for_update_on_startup = true\n' + CONFIG}, "config-key", id="config-update-enabled"),
    pytest.param({"config": b'check_for_update_on_startup = 0\n' + CONFIG}, "config-key", id="config-update-zero"),
    pytest.param({"config": CONFIG + b'[plugins."ccdan@dan-toy"]\nenabled = true\n'}, "config-key", id="config-plugin-enabled"),
    pytest.param({"config": CONFIG + b'[plugins."ccdan@dan-toy"]\nenabled = false\nextra = true\n'}, "config-key", id="config-plugin-extra"),
    pytest.param({"config": CONFIG + b'[plugins."ccdan@dan-toy"]\nenabled = false\n[plugins."other@x"]\nenabled = false\n'}, "config-key", id="config-plugin-other"),
    pytest.param({"config": b'mcp_servers = "x"\n' + CONFIG}, "config-key", id="config-mcp-not-table"),
    pytest.param({"config": CONFIG + b'[mcp_servers]\nx = "y"\n'}, "config-key", id="config-mcp-entry-not-table"),
    pytest.param({"config": CONFIG + b'[hooks.state."other@x:session_start:0"]\nenabled = true\n'}, "config-key", id="config-other-hook"),
    pytest.param({"config": b'not = [toml'}, "config-not-toml", id="config-invalid-toml"),
    pytest.param({"policy": None}, "policy-missing", id="policy-missing"),
    pytest.param({"environ": {"PROXY_HEADER": "placeholder"}}, "policy-env-unset", id="policy-env-unset"),
    pytest.param({"environ": {"PROXY_KEY": "placeholder", "PROXY_HEADER": " "}}, "policy-env-unset", id="policy-header-blank"),
    pytest.param({"hooks_file": b'{"hooks": {"changed": true}}'}, "codex-trust-stale", id="trust-changed"),
    pytest.param({"trusted_hooks_sha256": None}, "codex-trust-stale", id="trust-missing"),
    pytest.param({"argv": ARGV + ["-m", "other"]}, "model-flag", id="model-twice"),
    pytest.param({"argv": ARGV[:5] + ARGV[7:]}, "model-flag", id="model-missing"),
    pytest.param({"argv": ARGV + ["--model=x"]}, "model-flag", id="model-long-equals"),
    pytest.param({"argv": ARGV + ["-c", "key=value"]}, "override-flag", id="override-short"),
    pytest.param({"argv": ARGV + ["-ckey=value"]}, "override-flag", id="override-short-attached"),
    pytest.param({"argv": ARGV + ["--config", "key=value"]}, "override-flag", id="override-long"),
    pytest.param({"argv": ARGV + ["--oss"]}, "override-flag", id="override-oss"),
    pytest.param({"argv": ARGV + ["--local-provider", "x"]}, "override-flag", id="override-local-provider"),
    pytest.param({"argv": ARGV[:4] + ["different"] + ARGV[5:]}, "profile-flag", id="profile-other-stem"),
    pytest.param({"profile": PROFILE + b'\n'}, "profile-flag", id="profile-changed"),
    pytest.param({"argv": ARGV[:3] + ARGV[5:]}, "profile-flag", id="profile-flag-missing"),
])
def test_check_codex_launch(overrides, reason):
    if reason is None:
        assert check_codex_launch(**_arguments(overrides)) is None
        return
    with pytest.raises(CodexLaunchRefused) as exc:
        check_codex_launch(**_arguments(overrides))
    assert exc.value.reason == reason
