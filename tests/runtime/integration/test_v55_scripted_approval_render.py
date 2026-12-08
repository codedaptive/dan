import pytest


LAND = "/fixture/tools/bin/codeteam-land /fixture/team.toml"

# Each shape's change to a v5.5 landing team, beside `[land] approval`.
SHAPES = {
    "plain": lambda team: None,
    "send-back": lambda team: team.m.update(review="send-back"),
    "ccwuji": lambda team: team.m["land"].update(history="ccwuji"),
    "lab": lambda team: setattr(team, "lab", True),
}


@pytest.fixture
def scripted_team(role_team):
    role_team.assistants = {"Kong": {"role": "kong"}, "Nagatha": {"role": "nagatha"}, "Designer": {"role": "designer"},
                            "Perkins": {"role": "perkins"}}
    role_team.staff = lambda: ["orc", "Kong", "Nagatha", "Designer", "Perkins"]
    role_team.lane_channel = lambda name: role_team.root / name / "channel"
    role_team.lane_dir = lambda name: role_team.home / name
    role_team.lane_class_of = lambda name: ("", "", "coder")
    role_team.unit_wt = lambda name, feature: role_team.root / name / feature
    role_team.repo_name = "example"
    role_team.prefix = "example-"
    return role_team


@pytest.mark.parametrize(
    "approval,shape,role,present,absent",
    [
        pytest.param(None, "plain", "Kong", (f"{LAND} approve <change> <commit>",
                                             f"{LAND} would-merge <change>"), (), id="kong-unset"),
        pytest.param("scripted", "plain", "Kong", ("--kind security",),
                     (f"{LAND} approve", "would-merge", "send-back", "--with-fix", "jj squash --from"),
                     id="kong-scripted"),
        pytest.param("scripted", "ccwuji", "Kong", ("--kind security", "This team runs no `jj`"),
                     (f"{LAND} approve", "jj wrapper"), id="kong-scripted-ccwuji"),
        pytest.param(None, "plain", "Nagatha", ("Kong",), (), id="nagatha-unset"),
        pytest.param("scripted", "plain", "Nagatha", ("Cargo.lock",), ("Kong",), id="nagatha-scripted"),
        pytest.param("scripted", "lab", "Nagatha", ("Cargo.lock",), ("Kong",), id="nagatha-scripted-lab"),
        pytest.param(None, "plain", "cli", ("ready for approval",), (), id="zone-unset"),
        pytest.param("scripted", "plain", "cli", ("FIX-FORWARD",), ("Kong", "ready for approval"),
                     id="zone-scripted"),
        pytest.param("scripted", "send-back", "cli", ("FIX-FORWARD",),
                     ("Kong", "ready for approval", f"`{LAND} send-back`"), id="zone-scripted-send-back"),
        pytest.param("scripted", "lab", "cli", ("FIX-FORWARD",), ("Kong", "ready for approval"),
                     id="zone-scripted-lab"),
        pytest.param(None, "plain", "orc", ("Kong approves it (G5)", "approved by Kong (G5)"), (), id="orc-unset"),
        pytest.param("scripted", "plain", "orc", ("the landing tool approves itself",),
                     ("Kong approves", "approved by Kong", "message Kong"),
                     id="orc-scripted"),
        pytest.param("scripted", "plain", "Designer", ("`squash` are",), ("message to Kong",),
                     id="designer-scripted"),
        pytest.param(None, "plain", "Perkins", ("Kong alone reviews",), (), id="perkins-unset"),
        pytest.param("scripted", "plain", "Perkins", ("no seat reviews before landing",), ("Kong",),
                     id="perkins-scripted"),
    ],
)
def test_rendered_approval_tokens(runtime_codeteam, scripted_team, approval, shape, role, present, absent):
    scripted_team.m = {"land": {"enabled": True, "v55": True}}
    if approval is not None:
        scripted_team.m["land"]["approval"] = approval
    SHAPES[shape](scripted_team)
    lanes = {"lanes": {"cli": {"role": "zone", "path": ".", "job": "", "guide": "/fixture/guide.md"}}}
    runtime_codeteam.render_roles(scripted_team, lanes)
    roles = scripted_team.home / "roles"
    for file in roles.glob("*.md"):
        text = file.read_text()
        assert "{{" not in text
        assert "}}" not in text
    text = (roles / f"{role}.md").read_text()
    for token in present:
        assert token in text
    for token in absent:
        assert token not in text


def test_render_rejects_unknown_approval(runtime_codeteam, scripted_team):
    scripted_team.m = {"land": {"enabled": True, "v55": True, "approval": "later"}}
    with pytest.raises(SystemExit) as error:
        runtime_codeteam.render_roles(scripted_team, {"lanes": {}})
    assert "later" in str(error.value)
