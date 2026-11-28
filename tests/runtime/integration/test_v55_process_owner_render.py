from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("owner", [False, True], ids=["other", "owner"])
def test_process_owner_harness_rule(runtime_codeteam, tmp_path, monkeypatch, owner):
    tools = tmp_path / "tools"
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", tools)
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
    manifest = tools / "teams" / "codeteam-jj.toml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(f'product = "codeteam-jj"\nrepo = "{tools}"\nbase = "main"\n')
    root = tmp_path / "team"
    team = SimpleNamespace(
        m={}, home=tmp_path, root=root, repo=tools if owner else root,
        manifest=root / "team.toml", product="example", title="Example", base="main",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push",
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
    rule = runtime_codeteam.common_values(team)["harness_rule"]
    if owner:
        assert rule == runtime_codeteam.PROCESS_RULE_CODETEAM
        for token in ("through creator", "Bob-approved", "in-flight mission", "small patch", "pointed to creator",
                      "not worked"):
            assert token in rule
        assert "fix it" not in rule
        assert not any(line.startswith("- ") for line in rule.splitlines())
    else:
        say = f"{tools / 'v2' / 'bin' / 'codeteam2'} say {manifest} general"
        assert f"{say} Orc-Example REQUEST creator" in rule
        assert "REQUEST Orc-Codeteam-jj" not in rule
