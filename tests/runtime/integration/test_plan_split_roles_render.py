from pathlib import Path
from types import SimpleNamespace

import pytest


def make_team(home, manifest):
    root = Path("/fixture/team")
    return SimpleNamespace(
        m=manifest, home=home, root=root, repo=root, manifest=Path("/fixture/team.toml"),
        product="example", title="Example", base="main", integration="integration", exchange="exchange",
        general=root / "general", lab=False, builder="Nagatha", guard="Kong", guard_per="push",
        rulings=root / "rulings.md", target="main", backup=False, batch=0, local_only=False,
        assistants={"Designer": {"role": "designer"}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [], tier_of=lambda name: None,
        staff=lambda: ["orc", "Designer"],
    )


@pytest.fixture(params=[
    pytest.param({"land": {"enabled": True, "v55": True}}, id="v55"),
    pytest.param({"land": {"enabled": True}}, id="v54"),
])
def rendered_roles(runtime_codeteam, tmp_path, monkeypatch, request):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
    team = make_team(tmp_path, request.param)
    runtime_codeteam.render_roles(team, {"lanes": {}})
    return {
        "designer": (team.home / "roles" / "Designer.md").read_text(),
        "orc": (team.home / "roles" / "orc.md").read_text(),
    }


@pytest.mark.parametrize("role,tokens", [
    ("designer", ("current milestone example", "/fixture/tools/bin/codeteam-land /fixture/team.toml queue",
                  "/fixture/tools/bin/codeteam-land /fixture/team.toml findings --open", "/fixture/team/rulings.md")),
    ("orc", ("next review example",)),
])
def test_rendered_roles(rendered_roles, role, tokens):
    text = rendered_roles[role]
    for token in tokens:
        assert token in text
    assert "{{" not in text
    assert "}}" not in text
