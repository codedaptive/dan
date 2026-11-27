import pytest


@pytest.mark.parametrize("tokens,forbidden", [pytest.param(
    ('/fixture/tools/bin/codeteam-question /fixture/team.toml ask --id <ID> --problem "<the problem>"',),
    ("add one line to",), id="orc-no-designer-v55",
)])
def test_rendered_role_tokens_no_designer(runtime_codeteam, role_team, tokens, forbidden):
    role_team.m = {"land": {"enabled": True, "v55": True}}
    role_team.designers = lambda: []
    role_team.spec_authors = lambda: []
    role_team.assistants = {}
    role_team.staff = lambda: ["orc"]
    runtime_codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / "orc.md").read_text()
    for token in tokens:
        assert token in text
    for token in forbidden:
        assert token not in text
    assert "{{" not in text
    assert "}}" not in text
