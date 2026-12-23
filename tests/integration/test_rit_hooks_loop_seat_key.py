# codechi:test rit
import json
import os
from io import StringIO
from pathlib import Path

import pytest


@pytest.mark.parametrize("key, caller", [
    pytest.param("widget", "Coord-widget", id="coordinator-display"),
    pytest.param("widget-tools", "cOoRd-WiDgEt-ToOlS", id="case-insensitive-display"),
])
def test_rit_hooks_seat_key_loop_team_session_key_open_team(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, key: str, caller: str,
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    for name in tuple(os.environ):
        if name.startswith(("CODETEAM_", "HERDR_", "GIT_")):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(home / ".claude.json"))

    from codeteam2.program import open_team
    from dan.hooks.session import Session
    from dan.hooks.zone_guard.seat_key import seat_key
    from dan.program.hooks import LocalPorts
    from dan.team.team_session_key import team_session_key

    root = tmp_path / "team-seat-key"
    team_home = root / "team"
    team_home.mkdir(parents=True)
    manifest = tmp_path / "fixture.toml"
    manifest.write_text(
        'product = "seat-key-rit"\nbase = "main"\nrepo_name = "fixture"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(root))}\n',
    )
    (team_home / "team.json").write_text(json.dumps({
        "lanes": {key: {"path": "."}},
    }))
    env = {
        "HOME": str(home), "CODETEAM_HOME": str(Path(__file__).resolve().parents[2]),
        "CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": caller,
        "CODETEAM_ZONE": ".", "CODETEAM_SWT": str(root / "workcrews" / key / "repo"),
    }
    ports = LocalPorts(env)
    ports.team = open_team(manifest)
    ctx = Session(
        ports, env, root=Path(__file__).resolve().parents[2], cwd=str(tmp_path),
        python="python3", parent_pid=123,
        stdin=StringIO(), stdout=StringIO(), stderr=StringIO(),
    )
    session = team_session_key(ports.team, env)
    assert session is not None
    assert session.key == key
    assert seat_key(ctx) == key
