# codechi:test zit
import hashlib
import json
import shlex

import pytest

from codeteam2.program import open_team
from dan.model.model_refused import ModelRefused
from dan.team.constants import CODETEAM2


@pytest.mark.parametrize("seat,approval,profile_effort", [
    pytest.param("orc", "missing", "high", id="orc-approval-missing"),
    pytest.param("writer", "false", "high", id="writer-approval-false"),
    pytest.param("orc", "true", "high", id="orc-approved"),
    pytest.param("writer", "true", "high", id="writer-approved"),
    pytest.param("orc", "true", "low", id="resolved-effort-checked"),
])
def test_write_launch_script_codex_real(tmp_path, monkeypatch, seat, approval, profile_effort):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    monkeypatch.setenv("PROXY_KEY", "process-value")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "outside-process"))
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "launch-test"\nrepo = {json.dumps(str(repo))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        'repo_name = "scratch"\nbase = "main"\nmodel = "claude-opus-5-5"\n'
        'harness = "codex"\ncodex_model = "gpt-5.4"\neffort = "high"\n'
        '[[assistants]]\nname = "writer"\ntier = "design"\neffort = "high"\n'
        '[env]\nCODEX_HOME = "/outside-manifest"\n[v2]\nmcp = false\n'
    )
    config = tmp_path / ".codeteam"
    config.mkdir()
    binary = tmp_path / "installed" / "codex"
    trust = "0cbcae5314557c56e57b28e180f747b18ed858897d7489bcfc7e7ab3c58c6ac6"
    (config / "install.toml").write_text(
        (f"[harness]\ncodex = {approval}\n" if approval != "missing" else "")
        + f'[codex]\npath = {json.dumps(str(binary))}\nversion = "1.2"\n'
        + f'[codex.hooks_sha256]\nlaunch-test = "{trust}"\n'
    )
    policy = ('model_provider = "proxy"\n[model_providers.proxy]\n'
              'base_url = "http://proxy.invalid/v1"\nwire_api = "responses"\nenv_key = "PROXY_KEY"\n')
    (config / "codex-launch-policy.toml").write_text(policy)
    team = open_team(manifest)
    team.ports.seats.session.team_file.write_text('{"lanes": {}}')
    home = team.home / "codex-home"
    profiles = home / "profiles"
    profiles.mkdir(parents=True)
    (home / "config.toml").write_text(policy)
    hooks = home / "plugins/cache/ccdan@dan-launch-test/1.10.0/hooks/hooks.json"
    hooks.parent.mkdir(parents=True)
    hooks.write_bytes(b'{"hooks": {}}')
    profile = (f'model_reasoning_effort = "{profile_effort}"\ndeveloper_instructions = "seat text"\n'
               '[plugins."ccdan@dan-launch-test"]\nenabled = true\n')
    digest = hashlib.sha256(profile.encode()).hexdigest()
    snapshot = profiles / f"dan-launch-test-{seat}-{digest}.toml"
    snapshot.write_text(profile)
    target = team.session(seat)

    if approval != "true" or profile_effort != "high":
        with pytest.raises(ModelRefused) as error:
            team.write_launch_script(target)
        assert seat.lower() in str(error.value).lower()
        if approval != "true":
            assert "approv" in str(error.value).lower()
        else:
            assert "profile-key" in str(error.value)
        assert not (team.dir / "launch" / f"{seat}.sh").exists()
        return

    path, _ = team.write_launch_script(target)
    text = path.read_text()
    argv = shlex.split(text[text.index("\nexec ") + 1:])
    assert argv[:-1] == [
        "exec", str(binary), "--no-daemon", "-C", str(repo), "-p", f"dan-launch-test-{seat}-{digest}",
        "-m", "gpt-5.4", "-s", "danger-full-access", "-a", "never",
    ]
    exports = [line for line in text.splitlines() if line.startswith("export CODEX_HOME=")]
    assert exports == [f"export CODEX_HOME={shlex.quote(str(home))}"]
    assert f"{CODETEAM2} handoff {team.manifest} --read" in argv[-1]
