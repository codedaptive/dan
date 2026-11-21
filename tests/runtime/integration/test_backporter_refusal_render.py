from types import SimpleNamespace

import pytest


@pytest.fixture
def role_team(runtime_codeteam, tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", tmp_path / "tools")
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
    root = tmp_path / "team"
    return SimpleNamespace(
        m={}, home=tmp_path, root=root, repo=root,
        manifest=root / "team.toml", product="example", title="Example", base="main",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push", rulings=root / "rulings.md",
        target="main", backup=False, batch=0, local_only=False,
        assistants={"Backporter": {}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [],
        assistant_link_channel=lambda name, other: root / name / other,
        tier_of=lambda name: None, staff=lambda: ["orc", "Backporter"],
    )


def test_backporter_refusal_request_is_rendered(runtime_codeteam, role_team):
    runtime_codeteam.render_roles(role_team, {"lanes": {}})
    text = (role_team.home / "roles" / "Backporter.md").read_text()
    assert ('codeteam say Backporter Backporter REQUEST Orc-Example '
            '"BLOCKED <step>: <the refusal text, verbatim>"') in text
    assert "{{" not in text
    assert "}}" not in text
