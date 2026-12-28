# codechi:test zit
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("owner", [False, True], ids=["other", "owner"])
def test_process_owner_harness_rule(runtime_session, tmp_path, shared_files, owner):
    tools = tmp_path / "tools"
    runtime_session.TOOL_DIR = tools
    manifest = tools / "teams" / "codeteam-jj.toml"
    shared_files.ensure_folder(manifest.parent)
    shared_files.write_text(manifest, f'product = "codeteam-jj"\nrepo = "{tools}"\nbase = "main"\n')
    root = tmp_path / "team"
    team = SimpleNamespace(
        m={}, home=tmp_path, root=root, repo=tools if owner else root,
        manifest=root / "team.toml", product="example", title="Example", base="main",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push",
        target="main", mirror_remote="none", batch=0, local_only=False,
        assistants={"Backporter": {}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [],
        assistant_link_channel=lambda name, other: root / name / other,
        tier_of=lambda name: None, staff=lambda: ["orc", "Backporter"],
    )
    values = runtime_session.common_values(team)
    assert values["plan_check"] == "codeteam plan-check"
    rule = values["harness_rule"]
    if owner:
        assert rule == runtime_session.PROCESS_RULE_OTHER_TEAMS
        for token in ("through creator", "approved by the product's owner", "in-flight mission", "small patch", "pointed to creator",
                      "not worked"):
            assert token in rule
        assert "fix it" not in rule
        assert not any(line.startswith("- ") for line in rule.splitlines())
    else:
        say = f"{tools / 'v2' / 'bin' / 'codeteam2'} say {root / 'team.toml'} general"
        assert f"{say} Orc-Example REQUEST creator" in rule
        assert say == f"{values['link_say']} general"
        assert str(manifest) not in rule
        assert "team-dan" not in rule
        assert "REQUEST Orc-Codeteam-jj" not in rule
