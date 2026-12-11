"""codeteam v2 unit tests: Team.render_roles adds no rule to an owner's role."""


def test_render_roles_preserves_owner_role(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from codeteam2.team import Team
    from codeteam2.team.team_render_roles import v1

    team = Team.__new__(Team)
    team.t = SimpleNamespace(home=tmp_path)
    team.product = "codeteam-jj"
    team.team_json = lambda: {}
    monkeypatch.setattr(v1, "render_roles", lambda *_: None)
    roles = tmp_path / "roles"
    roles.mkdir()
    role = roles / "x.md"
    text = "# Owner role\n\nOwner process rules.\n"
    role.write_text(text)

    team.render_roles()

    assert role.read_text() == text
