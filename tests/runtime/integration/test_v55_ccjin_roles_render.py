import pytest


@pytest.mark.parametrize(
    "kind,land,lane_name,lane",
    [
        pytest.param(
            "ccjin", {"enabled": True, "v55": True, "root_files": ["jin.toml"]}, "cli",
            {"role": "zone", "path": "crates/cli", "job": "", "guide": "/fixture/guide.md"},
            id="ccjin-folder-lane",
        ),
        pytest.param(
            "refused", {"enabled": True, "v55": True, "root_files": ["jin.toml"]}, "core",
            {"role": "zone", "path": ".", "job": "", "guide": "/fixture/guide.md", "owns": ["bin/x"]},
            id="ccjin-owns-lane-refused",
        ),
        pytest.param(
            "refused", {"enabled": True, "v55": True, "root_files": ["jin.toml"]}, "gitio",
            {"role": "zone", "path": "crates/gitio", "job": "", "guide": "/fixture/guide.md",
             "owns": ["crates/testkit"]},
            id="ccjin-owns-lane-with-path-refused",
        ),
    ],
)
def test_render_roles_ccjin(runtime_codeteam, role_team, monkeypatch, kind, land, lane_name, lane):
    role_team.m = {"land": land}
    role_team.lane_channel = lambda name: role_team.root / name / "channel"
    role_team.lane_class_of = lambda name: ("", "", "coder")
    role_team.unit_wt = lambda name, feature: role_team.root / name / feature
    role_team.prefix = "example-"
    monkeypatch.setattr(runtime_codeteam, "lane_wt", lambda t, name, rec: t.root / name)
    monkeypatch.setattr(runtime_codeteam, "lane_cwd", lambda t, name, rec: t.root / name)
    monkeypatch.setattr(runtime_codeteam, "lane_branch", lambda t, name, rec: t.prefix + name)
    monkeypatch.setattr(runtime_codeteam, "branch_rows", lambda t, lane_branch="Lane branches": "")
    monkeypatch.setattr(runtime_codeteam, "coord_name", lambda name: "Simms")
    team = {"lanes": {lane_name: lane}}
    roles = role_team.home / "roles"

    if kind == "refused":
        with pytest.raises(SystemExit, match=rf"lane '{lane_name}'"):
            runtime_codeteam.render_roles(role_team, team)
        assert not roles.exists()
        return

    runtime_codeteam.render_roles(role_team, team)
    rendered = (roles / "cli.md").read_bytes()

    text = rendered.decode()
    g1 = next(line for line in text.splitlines() if line.startswith("2. **G1, G2:**"))
    for token in ("ccjin run --level unit crates/cli", "ccjin status", "ccjin show", "runs nothing"):
        assert token in g1
    assert "test-runner" not in g1
    section = text.split("## Your leads' commands", 1)[1].split("\n## ", 1)[0]
    lines = section.splitlines()
    join = next(line for line in lines if line.startswith("- Join the zone"))
    for token in ("ccjin status --level unit crates/cli", "ccjin run --level unit crates/cli"):
        assert token in join
    allowed = next(line for line in lines if line.startswith("- The lead runs only"))
    assert "`ccjin run`, `ccjin status`, `ccjin show`" in allowed
    assert any(line.startswith("- ") and line not in (join, allowed)
               and "ccjin status" in line and "ccjin show" in line and "nothing runs" in line
               and "ccjin run" not in line for line in lines)
    assert "{{" not in text
    assert "}}" not in text


def test_render_roles_without_ccjin(runtime_codeteam, role_team, monkeypatch):
    role_team.m = {"land": {"enabled": True, "v55": True}}
    role_team.lane_channel = lambda name: role_team.root / name / "channel"
    role_team.lane_class_of = lambda name: ("", "", "coder")
    role_team.unit_wt = lambda name, feature: role_team.root / name / feature
    role_team.prefix = "example-"
    monkeypatch.setattr(runtime_codeteam, "lane_wt", lambda t, name, rec: t.root / name)
    monkeypatch.setattr(runtime_codeteam, "lane_cwd", lambda t, name, rec: t.root / name)
    monkeypatch.setattr(runtime_codeteam, "lane_branch", lambda t, name, rec: t.prefix + name)
    monkeypatch.setattr(runtime_codeteam, "branch_rows", lambda t, lane_branch="Lane branches": "")
    monkeypatch.setattr(runtime_codeteam, "coord_name", lambda name: "Simms")
    team = {"lanes": {"cli": {"role": "zone", "path": "crates/cli", "job": "", "guide": "/fixture/guide.md"}}}

    runtime_codeteam.render_roles(role_team, team)
    text = (role_team.home / "roles" / "cli.md").read_text()
    g1 = next(line for line in text.splitlines() if line.startswith("2. **G1, G2:**"))
    assert "test-runner" in g1
    assert "ccjin run" not in g1
    assert "ccjin status" not in g1
    assert "{{" not in text
    assert "}}" not in text
