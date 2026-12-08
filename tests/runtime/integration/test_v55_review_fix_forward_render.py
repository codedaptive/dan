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
        builder="Nagatha", guard="Kong", guard_per="push",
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


LAND = "/fixture/tools/bin/codeteam-land /fixture/team.toml"
KONG_SEND_BACK = (f"{LAND} send-back <change> <commit> --finding", f"{LAND} sent-back-drop <change>")
KONG_FIX_FORWARD = (
    "--kind boundary", "--severity 1", "FIX-FORWARD:", f"{LAND} squash <zone> --fixes",
    f"{LAND} approve <change> <commit>", "codeteam say <zone> Kong NOTE", "evidence-missing", "`--kind test`, and it never holds your approval",
    'finding <change> --zone <zone> --where <file> --severity <1-3> --kind convention --what "small-files rule <n>: <what>"',
)


@pytest.mark.parametrize(
    "role,review,present,absent",
    [
        pytest.param("kong", None, KONG_SEND_BACK, ("codegraph", "CodeGraph"), id="kong-default"),
        pytest.param("kong", "send-back", KONG_SEND_BACK, ("codegraph", "CodeGraph"), id="kong-send-back"),
        pytest.param("kong", "fix-forward", KONG_FIX_FORWARD,
                     (" send-back <change>", "sent-back-drop", ", unless your other findings hold it", "codegraph", "CodeGraph", "test-not-shown"), id="kong-fix-forward"),
        pytest.param("orc", "fix-forward", ("Kong sends no other finding back either, an evidence-missing finding",), ("test-not-shown",), id="orc-fix-forward"),
        pytest.param("zone", None, (f"`{LAND} send-back`",), (), id="zone-default"),
        pytest.param("zone", "send-back", (f"`{LAND} send-back`",), (), id="zone-send-back"),
        pytest.param("zone", "fix-forward", ("FIX-FORWARD:", "boundary"), (f"`{LAND} send-back`",), id="zone-fix-forward"),
    ],
)
def test_rendered_review_tokens(runtime_codeteam, role_team, monkeypatch, role, review, present, absent):
    role_team.m = {"land": {"enabled": True, "v55": True}}
    if review is not None:
        role_team.m["review"] = review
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
    text = (role_team.home / "roles" / {"zone": "cli.md", "kong": "Kong.md", "orc": "orc.md"}[role]).read_text()
    for token in absent:
        assert token not in text
    for token in present:
        assert token in text
    assert "{{" not in text
    assert "}}" not in text


def test_render_rejects_unknown_review(runtime_codeteam, role_team):
    role_team.m = {"land": {"enabled": True, "v55": True}, "review": "later"}
    error = None
    try:
        runtime_codeteam.render_roles(role_team, {"lanes": {}})
    except SystemExit as exc:
        error = exc
    assert error is not None
    assert "later" in str(error)
