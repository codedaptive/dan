# codechi:test zit
import json
import shlex
from unittest.mock import Mock

from codeteam2.program import open_team
from dan.team.constants import CODETEAM2


def test_write_launch_script_codex_real(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "launch-test"\nrepo = {json.dumps(str(repo))}\n'
        f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
        'repo_name = "scratch"\nbase = "main"\nmodel = "claude-opus-5-5"\n'
        'harness = "codex"\ncodex_model = "gpt-5.4"\n'
        '[[assistants]]\nname = "writer"\ntier = "design"\nharness = "claude"\n'
        '[v2]\nmcp = false\n'
    )
    team = open_team(manifest)
    team.ports.seats.session.team_file.write_text('{"lanes": {}}')
    seats = team.ports.seats
    seats.codex_bin = str(tmp_path / "installed" / "codex")
    seats.snapshot = str(tmp_path / "checked-profile.toml")
    seats.policy = tmp_path / "host-policy.toml"
    seats.team_config = tmp_path / "team-config.toml"
    seats.check_codex_launch = Mock()

    path, _ = team.write_launch_script(team.session("orc"))
    text = path.read_text()
    argv = shlex.split(text[text.index("\nexec ") + 1:])
    assert argv[:-1] == [
        "exec", str(tmp_path / "installed" / "codex"), "--no-daemon",
        "-C", str(repo), "-p", str(tmp_path / "checked-profile.toml"),
        "-m", "gpt-5.4", "-s", "danger-full-access", "-a", "never",
    ]
    assert f"export CODEX_HOME={shlex.quote(str(team.home / 'codex-home'))}" in text
    assert f"{CODETEAM2} handoff {team.manifest} --read" in argv[-1]
