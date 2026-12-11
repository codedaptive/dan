import re

import pytest


@pytest.mark.parametrize(
    "role, link, sender",
    [
        pytest.param("orc", "<team>", "Orc-Example", id="orchestrator"),
        pytest.param("Backporter", "lab", "Backporter", id="backporter"),
    ],
)
def test_render_roles_link_routes(runtime_codeteam, role_team, tmp_path, monkeypatch, role, link, sender):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", tmp_path / "tools")
    role_team.m = {"links": ["moot"], "assistants": [
        {"name": "Backporter", "role": "backporter", "links": ["lab"]},
    ], "land": {"enabled": True, "v55": True}}
    role_team.links = role_team.m["links"]
    role_team.assistants = {a["name"]: a for a in role_team.m["assistants"]}
    role_team.links_dir = role_team.root.parent / "team-links"
    role_team.link_channel = runtime_codeteam.Team.link_channel.__get__(role_team)
    role_team.assistant_links = runtime_codeteam.Team.assistant_links.__get__(role_team)
    role_team.assistant_link_channel = runtime_codeteam.Team.assistant_link_channel.__get__(role_team)
    role_team.staff = lambda: ["orc", "Backporter"]

    runtime_codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / f"{role}.md").read_text()
    section = text.split("## Linked teams", 1)[1].split("\n## ", 1)[0]
    assert (f"{tmp_path / 'tools'}/v2/bin/codeteam2 say {role_team.manifest} "
            f"link:{link} {sender} <TYPE> <TO> <text>") in text
    assert "team-links" not in section
    assert not re.search(r"\S+\.log(?=\W|$)", section)
    if role == "Backporter":
        assert "bin/codeteam say" not in section
