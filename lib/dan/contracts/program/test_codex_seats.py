import json

import pytest

from dan.adapters.team import LegacySeats
from dan.program.session import open_session, runtime_ports
from v2.codeteam2.program import loop_manifest


@pytest.fixture
def codex_seats(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PROXY_KEY", "process-value")
    manifest = tmp_path / "toy.toml"
    manifest.write_text(f'product = "toy"\nrepo = "{tmp_path}/repo"\nbase = "main"\n'
                        f'worktree_root = "{tmp_path}/base"\n'
                        'repo_name = "repo"\n'
                        '[[lanes]]\nname = "alpha"\npath = "pkg/alpha"\n'
                        f'workdir = "{tmp_path}/lane-launch"\n')
    v1 = open_session(runtime_ports(), None)
    team = loop_manifest(v1)(str(manifest))
    team.team_file.parent.mkdir(parents=True, exist_ok=True)
    team.team_file.write_text(json.dumps({"lanes": {"alpha": {"path": "pkg/alpha",
                                                            "workdir": str(tmp_path / "lane-launch")}}}))
    config_dir = team.home / "codex-home"
    profiles = config_dir / "profiles"
    profiles.mkdir(parents=True)
    profile = ('model_reasoning_effort = "high"\ndeveloper_instructions = "seat text"\n'
               '[plugins."ccdan@dan-toy"]\nenabled = true\n')
    digest = "24c727b03712a6f9d5b3b856369f0fc6d593d0e50f3921f9f619f6d4c4f8ac31"
    for seat in ("orc", "alpha"):
        (profiles / f"dan-toy-{seat}-{digest}.toml").write_text(profile)
    policy = ('model_provider = "proxy"\n[model_providers.proxy]\n'
              'base_url = "http://proxy.invalid/v1"\nwire_api = "responses"\nenv_key = "PROXY_KEY"\n')
    (config_dir / "config.toml").write_text(
        policy + f'\n[projects.{json.dumps(str(tmp_path / "repo"))}]\ntrust_level = "trusted"\n')
    policy_path = tmp_path / ".codeteam" / "codex-launch-policy.toml"
    policy_path.parent.mkdir()
    policy_path.write_text(policy)
    for version, content in (("1.9.0", b'old'), ("1.10.0", b'{"hooks": {}}')):
        hooks = config_dir / "plugins" / "cache" / "ccdan@dan-toy" / version / "hooks" / "hooks.json"
        hooks.parent.mkdir(parents=True)
        hooks.write_bytes(content)
    def build(trust="0cbcae5314557c56e57b28e180f747b18ed858897d7489bcfc7e7ab3c58c6ac6"):
        return LegacySeats(v1, team, install_record={"codex_path": "/opt/tools/codex", "codex_version": "1.2"},
                           hooks_sha256=trust)
    return build, config_dir, policy_path, digest
