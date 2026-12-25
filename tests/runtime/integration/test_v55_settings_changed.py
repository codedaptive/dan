# codechi:test zit
import pytest

from dan.runtime import seat_settings_digests, seats_with_changed_settings


@pytest.mark.parametrize(
    "layout,new_content,expected",
    [
        ("regular", '{"changed": true}', ["orc"]),
        ("regular", "{}", []),
        ("inside-local-link", '{"changed": true}', ["orc"]),
        ("inside-link", '{"changed": true}', ["orc"]),
        ("outside-link", '{"changed": true}', []),
    ],
    ids=["changed-settings", "unchanged-settings", "local-link-inside", "link-source-changed",
         "settings-link-outside"],
)
def test_changed_settings_seats(runtime_session, shared_files, team, layout, new_content, expected):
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
    target = claude / "settings.json" if layout == "regular" else team.home / "claude/settings.json"
    shared_files.ensure_folder(target.parent)
    shared_files.write_text(target, "{}")
    if layout != "regular":
        name = "settings.local.json" if layout == "inside-local-link" else "settings.json"
        shared_files.symlink(claude / name, target)
    before = seat_settings_digests(runtime_session, team, {"lanes": {}})
    shared_files.write_text(target, new_content)
    after = seat_settings_digests(runtime_session, team, {"lanes": {}})
    assert seats_with_changed_settings(before, after) == expected
