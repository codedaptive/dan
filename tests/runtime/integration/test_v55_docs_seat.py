import sys
import tomllib
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("name", [pytest.param("Docs", id="docs-assistant")])
def test_render_roles_docs(runtime_codeteam, role_team, name):
    role_team.m = {"land": {"enabled": True, "v55": True}}
    role_team.assistants = {name: {"name": name, "agent": "docs", "tier": "design"}}
    role_team.staff = lambda: ["orc", name]
    runtime_codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / f"{name}.md").read_text()
    assert "{{" not in text
    assert "}}" not in text
    assert "/fixture/tools/bin/codeteam-land /fixture/team.toml docs-next" in text
    assert "/fixture/tools/bin/codeteam-land /fixture/team.toml docs-done" in text
    assert "/fixture/tools/bin/codeteam-land /fixture/team.toml join" in text
    assert "docs-land" not in text
    assert "| `Docs` |" in (role_team.home / "roles" / "orc.md").read_text()


@pytest.mark.parametrize("setting,expected", [
    pytest.param("", "claude-haiku-4-5", id="default"),
    pytest.param('docs_model = "local-model-x"\n', "local-model-x", id="override"),
])
def test_launch_target_docs(runtime_codeteam, v55_zone_team, setting, expected):
    path = v55_zone_team.team.manifest
    text = path.read_text().replace(
        "[land]\n", '[[assistants]]\nname = "Docs"\nagent = "docs"\ntier = "design"\n[land]\n' + setting
    )
    path.write_text(text)
    team = runtime_codeteam.Team(path)
    target = runtime_codeteam.launch_target(team, {"lanes": {}}, "Docs")
    assert target[2] == "docs"
    assert target[5] == expected


@pytest.mark.parametrize("seats,existing,new,expected", [
    pytest.param("", "", True, "Docs", id="default-name"),
    pytest.param('[seats]\ndocs = "Scribe"\n', "", True, "Scribe", id="configured-name"),
    pytest.param("", '[[assistants]]\nname = "Existing"\nagent = "docs"\ntier = "design"\n',
                 True, None, id="already-present"),
    pytest.param("", "", False, None, id="not-new"),
])
def test_add_docs_seat(runtime_codeteam, v55_zone_team, monkeypatch, seats, existing, new, expected):
    monkeypatch.setitem(sys.modules, "codeteam_seat_name", SimpleNamespace(
        seat_name=lambda manifest, seat: manifest.get("seats", {}).get(seat, "Docs")
    ))
    path = v55_zone_team.team.manifest
    path.write_text(path.read_text().replace("[land]\n", existing + seats + "[land]\n"))
    before = path.read_bytes()
    team = runtime_codeteam.Team(path)
    runtime_codeteam.add_docs_seat(team, new)
    if expected is None:
        assert path.read_bytes() == before
    else:
        assistants = tomllib.loads(path.read_text())["assistants"]
        docs = [assistant for assistant in assistants if assistant.get("agent") == "docs"]
        assert len(docs) == 1
        assert docs[0]["name"] == expected
        assert docs[0]["tier"] == "design"
