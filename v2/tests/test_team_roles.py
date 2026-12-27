# codechi:test rit
"""Team.render_roles preserves the owner's role."""
from dan.team.team import Team
from dan.testing.team import SAVE_PUSH_OFF


def test_render_roles_preserves_owner_role(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, product="codeteam-jj", assistants={"x": {}}), SAVE_PUSH_OFF)
    role = team.home / "roles/x.md"
    text = "# Owner role\n\nOwner process rules.\n"
    team.ports.seats.role_templates["x"] = text
    team.render_roles()
    assert team.ports.files.read_text(role) == text
