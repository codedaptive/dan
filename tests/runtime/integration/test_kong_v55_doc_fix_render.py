from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def role_team(runtime_codeteam, tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", Path("/fixture/tools"))
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
    root = Path("/fixture/team")
    return SimpleNamespace(
        m={"land": {"enabled": True, "v55": True}}, home=tmp_path, root=root, repo=root,
        manifest=Path("/fixture/team.toml"), product="example", title="Example", base="main",
        integration="integration", exchange="exchange", general=root / "general", lab=False,
        builder="Nagatha", guard="Kong", guard_per="push", rulings=root / "rulings.md",
        target="main", backup=False, batch=0, local_only=False,
        assistants={"Kong": {"role": "kong"}}, links=[],
        orc_name=lambda: "Orc-Example", cmd=lambda verb: f"codeteam {verb}",
        int_wt=lambda: root / "integration", ex_wt=lambda: root / "exchange",
        ledger=lambda name: root / "ledger" / name, spec_authors=lambda: ["Designer"],
        designers=lambda: ["Designer"], assistant_channel=lambda name: root / name,
        assistant_cwd=lambda name: root, assistant_links=lambda name: [],
        assistant_link_channel=lambda name, other: root / name / other,
        tier_of=lambda name: None, staff=lambda: ["orc", "Kong"],
    )


@pytest.mark.parametrize(
    "role,v55,tokens",
    [
        pytest.param("zone", True, (
            "/fixture/tools/bin/codeteam-land /fixture/team.toml squash cli --fixes "
            "<finding id or slow#N> [--fixes <...>] [-m <message>]",
            "exit 1", "`doc-fix`",
        ), id="zone-v55"),
        pytest.param("kong", True, (
            'finding <change> --zone <zone> --where <file> --severity <1-3> --kind convention --what "small-files rule <n>: <what>"',
            "jj squash --from <fix> --into <squash>",
            "jj workspace remove",
            "jj interdiff",
            "approve <change> <reviewed> --with-fix <fix>",
        ), id="kong-v55"),
        pytest.param("zone", False, (
            "roles/", "docs/design/", "rules/",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml finding",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml land <wo> --fixes <finding-id>",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml wo-tag <wo> --fixes <finding-id>",
        ), id="zone-v54"),
        pytest.param("kong", False, (
            "roles/", "docs/design/", "rules/",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml doc-fix <wo> -m <message>",
            "/fixture/tools/bin/codeteam-land /fixture/team.toml finding",
        ), id="kong-v54"),
    ],
)
def test_rendered_role_tokens(runtime_codeteam, role_team, monkeypatch, role, v55, tokens):
    role_team.m = {"land": {"enabled": True, "v55": v55}}
    lanes = {"lanes": {}}
    if role == "zone":
        role_team.lane_channel = lambda name: role_team.root / name / "channel"
        role_team.lane_class_of = lambda name: ("", "", "coder")
        role_team.unit_wt = lambda name, feature: role_team.root / name / feature
        role_team.prefix = "example-"
        monkeypatch.setattr(runtime_codeteam, "lane_wt", lambda t, name, rec: t.root / name)
        monkeypatch.setattr(runtime_codeteam, "lane_cwd", lambda t, name, rec: t.root / name)
        monkeypatch.setattr(runtime_codeteam, "lane_branch", lambda t, name, rec: t.prefix + name)
        monkeypatch.setattr(runtime_codeteam, "branch_rows", lambda t, lane_branch="Lane branches": "")
        monkeypatch.setattr(runtime_codeteam, "coord_name", lambda name: "Simms")
        lanes = {"lanes": {"cli": {"role": "zone", "path": ".", "job": "", "guide": "/fixture/guide.md"}}}
    runtime_codeteam.render_roles(role_team, lanes)
    text = (role_team.home / "roles" / ("cli.md" if role == "zone" else "Kong.md")).read_text()
    for token in tokens:
        assert token in text
    if role == "kong" and v55:
        prefix = "| First review | `"
        assert prefix in text
        show_row = text.split(prefix, 1)[1].split("`", 1)[0]
        assert show_row.endswith(" show <change>")
        land = show_row.removesuffix(" show <change>")
        assert f"| `{land} approve <change> <reviewed> --with-fix <fix>` |" in text
        assert "approve the squash at its new commit" not in text
        assert "then approve at the new commit" not in text
    assert "{{" not in text
    assert "}}" not in text
