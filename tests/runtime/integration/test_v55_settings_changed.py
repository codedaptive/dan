# codechi:test zit
import pytest


@pytest.mark.parametrize(
    "layout,changed_paths,expected",
    [
        ("regular", [".claude/settings.json"], ["orc"]),
        ("regular", ["other.txt"], []),
        ("inside-link", ["team/claude/settings.json"], ["orc"]),
        ("outside-link", [".claude/settings.json", "team/claude/settings.json"], []),
    ],
    ids=["changed-settings", "unchanged-settings", "local-link-inside", "settings-link-outside"],
)
def test_changed_settings_seats(runtime_session, shared_files, team, layout, changed_paths, expected):
    team.product, team.assistants = "demo", {}
    seat_folder = team.root / "zwt/cli" if layout == "outside-link" else team.root
    team.home = team.root / "team"
    role = team.home / "roles/orc.md"
    runtime_session.launch_target = lambda *args: (seat_folder, "Orc", "", role, "", "")
    runtime_session._env = lambda *args: {"flags": ["--model", "test"]}
    runtime_session.ports.walk = lambda path, **kw: shared_files.walk(path) if shared_files.is_dir(path) else []
    claude = seat_folder / ".claude"
    shared_files.ensure_folder(claude)
    shared_files.write_text(seat_folder / ".git", "gitdir: /repo")
    if layout == "regular":
        shared_files.write_text(claude / "settings.json", "{}")
    else:
        shared_files.ensure_folder(team.home / "claude")
        shared_files.write_text(team.home / "claude/settings.json", "{}")
        name = "settings.local.json" if layout == "inside-link" else "settings.json"
        shared_files.symlink(claude / name, team.home / "claude/settings.json")
    assert runtime_session.changed_settings_seats(team, {"lanes": {}}, changed_paths) == expected
