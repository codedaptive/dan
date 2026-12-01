"""Relinking provisions eligible session and lane folders with a real team."""

import json

import pytest


def _team(runtime_codeteam, tmp_path, *, v55, assistants=""):
    root = tmp_path / "root"
    claude = root / "team" / "claude"
    for entry in ("agents", "skills", "hooks", "rules", "commands"):
        (claude / entry).mkdir(parents=True)
    (claude / "settings.json").write_text("{}\n")
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        'product = "test"\nbase = "main"\nrepo_name = "repo"\n'
        f'repo = {json.dumps(str(tmp_path / "repo"))}\n'
        f'worktree_root = {json.dumps(str(root))}\n'
        + assistants
        + ('[land]\nenabled = true\nv55 = true\n' if v55 else '')
    )
    return runtime_codeteam.Team(manifest)


def test_relink_creates_session_folder_but_skips_other_missing_folders(runtime_codeteam, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    external = tmp_path / "external"
    external.mkdir()
    assistants = (
        '[[assistants]]\nname = "Nagatha"\ntier = "integration"\n'
        '[[assistants]]\nname = "OwnHome"\n'
        f'home = {json.dumps(str(tmp_path / "homes" / "OwnHome"))}\n'
        '[[assistants]]\nname = "External"\nexternal = true\n'
        f'home = {json.dumps(str(external))}\n'
    )
    t = _team(runtime_codeteam, tmp_path, v55=True, assistants=assistants)

    runtime_codeteam.relink_claude(t, {"lanes": {"cli": {"path": "."}}})

    root = tmp_path / "root"
    claude = root / "integration" / "Nagatha" / ".claude"
    assert claude.is_dir()
    assert (claude / "agent-memory").is_symlink()
    assert (claude / "agent-memory").resolve() == root / "integration" / "agent-memory"
    assert (claude / "agents").is_symlink()
    assert (claude / "agents").resolve() == root / "team" / "claude" / "agents"
    assert capsys.readouterr().out == "  claude links: updated in Nagatha\n"
    assert not (tmp_path / "homes" / "OwnHome").exists()
    assert not (external / ".claude").exists()
    assert not (root / "workcrews" / "cli").exists()
    assert not (root / "integration" / "repo-main-integration").exists()


@pytest.mark.parametrize(
    ("v55", "zone_exists", "foreign", "ready", "expected"),
    [
        pytest.param(True, True, False, False, "linked", id="v55-existing-zone"),
        pytest.param(True, False, False, False, "absent", id="v55-missing-zone"),
        pytest.param(True, True, True, False, "foreign", id="v55-foreign-claude"),
        pytest.param(False, True, False, False, "unlinked", id="non-v55-existing-zone"),
        pytest.param(True, True, False, True, "linked-once", id="v55-lane-cwd-ready-zone"),
    ],
)
def test_relink_lane_zone_folder(runtime_codeteam, monkeypatch, tmp_path, capsys, v55, zone_exists, foreign,
                                 ready, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    t = _team(runtime_codeteam, tmp_path, v55=v55)
    root = tmp_path / "root"
    zone = root / "zwt" / "training"
    if zone_exists:
        zone.mkdir(parents=True)
    if foreign or ready:
        (zone / ".claude").mkdir()
        (zone / ".claude" / ".gitignore").write_text("local\n" if foreign else "*\n")
    if ready:
        (zone / ".jj").mkdir()
        (zone / ".git").write_text("gitdir: /repo/.git/worktrees/training\n")

    runtime_codeteam.relink_claude(t, {"lanes": {"training": {"path": "."}}})

    if expected in ("linked", "linked-once"):
        assert (zone / ".claude" / "agents").is_symlink()
        assert (zone / ".claude" / "agents").resolve() == root / "team" / "claude" / "agents"
        assert (zone / ".claude" / "agent-memory").is_symlink()
        assert (zone / ".claude" / "agent-memory").resolve() == root / "workcrews" / "training" / "ledger" / "memory"
        if expected == "linked-once":
            assert capsys.readouterr().out == "  claude links: updated in training\n"
    elif expected == "absent":
        assert not (root / "zwt").exists()
    elif expected == "foreign":
        assert (zone / ".claude" / ".gitignore").read_text() == "local\n"
        assert not (zone / ".claude" / "agents").exists()
    else:
        assert not (zone / ".claude").exists()
