import json

import pytest


@pytest.mark.parametrize(
    "lane,g1,join,checks",
    [
        pytest.param("cli", "ccjin run --level unit crates/cli", "ccjin status --level unit crates/cli", None,
                     id="folder-cli"),
        pytest.param("core", "ccjin run typecheck core-unit", "ccjin status typecheck core-unit",
                     {"unit": ["typecheck", "core-unit"], "zone": ["core-zone"]}, id="owns-core"),
        pytest.param("gitio", "ccjin run gitio-unit", "ccjin status gitio-unit", {"unit": ["gitio-unit"]},
                     id="folder-gitio-ids"),
    ],
)
def test_render_roles_mixed(runtime_codeteam, jin_team, lane, g1, join, checks):
    lanes = '''
[[lanes]]
name = "cli"
path = "crates/cli"
[[lanes]]
name = "core"
path = "."
owns = ["bin/x"]
jin_checks = { unit = ["typecheck", "core-unit"], zone = ["core-zone"] }
[[lanes]]
name = "gitio"
path = "crates/gitio"
jin_checks = { unit = ["gitio-unit"] }
'''
    records = {name: {"path": path, "owns": ["old"], "role": "owner", "job": "", "guide": "old"}
               for name, path in (("cli", "crates/cli"), ("core", "."), ("gitio", "crates/gitio"))}
    team, data = jin_team(lanes, records)
    runtime_codeteam.render_roles(team, data)
    text = (team.home / "roles" / f"{lane}.md").read_text()
    line = next(line for line in text.splitlines() if line.startswith("2. **G1, G2:**"))
    assert g1 in line
    if checks is not None:
        assert "--level" not in line
    section = text.split("## Your leads' commands", 1)[1].split("\n## ", 1)[0]
    line = next(line for line in section.splitlines() if line.startswith("- Join the zone"))
    assert join in line
    if checks is not None:
        assert "--level" not in line
    if lane == "core":
        assert "ccjin run typecheck core-unit" in line
    disk_lane = json.loads(team.team_file.read_text())["lanes"][lane]
    if checks is None:
        assert "jin_checks" not in disk_lane
    else:
        assert disk_lane["jin_checks"] == checks


def test_render_roles_refuses_owns_without_ids(runtime_codeteam, jin_team):
    lanes = '[[lanes]]\nname = "core"\npath = "."\nowns = ["bin/x"]\n'
    team, data = jin_team(lanes, {"core": {"path": ".", "owns": ["old"]}})
    with pytest.raises(SystemExit, match=r"lane 'core'.*jin_checks"):
        runtime_codeteam.render_roles(team, data)
    assert not list((team.home / "roles").glob("*.md"))


@pytest.mark.parametrize("entrypoint", ["render_roles", "sync_lanes"])
@pytest.mark.parametrize(
    "lanes,name,path,owns,checks,identifier",
    [
        pytest.param('[[lanes]]\npath = "."\nowns = ["bin/x"]\njin_checks = { unit = ["u"] }\n',
                     "", ".", ["bin/x"], {"unit": ["u"]}, "bin/x", id="owns"),
        pytest.param('[[lanes]]\npath = "crates/gitio"\njin_checks = { unit = ["g"] }\n',
                     "gitio", "crates/gitio", [], {"unit": ["g"]}, "crates/gitio", id="folder"),
    ],
)
def test_render_roles_refuses_nameless_jin_checks(runtime_codeteam, jin_team, lanes, name, path, owns, checks,
                                                   identifier, entrypoint):
    record = {"path": path, "owns": ["old"] if entrypoint == "sync_lanes" else owns,
              "jin_checks": checks, "role": "owner", "job": "", "guide": "old"}
    team, data = jin_team(lanes, {name: record})
    before = team.team_file.read_bytes()
    with pytest.raises(SystemExit) as exc:
        getattr(runtime_codeteam, entrypoint)(team, data)
    assert identifier in str(exc.value)
    assert "name" in str(exc.value)
    if entrypoint == "sync_lanes":
        assert team.team_file.read_bytes() == before
    else:
        assert not list((team.home / "roles").glob("*.md"))


def test_render_roles_refuses_pinned_missing_unit(runtime_codeteam, jin_team, tmp_path):
    repo = str(tmp_path / "repo")
    lanes = (f'[[lanes]]\nname = "pin"\nrepo = {json.dumps(repo)}\nref = "main"\n'
             'jin_checks = { zone = ["z"] }\n')
    record = {"path": ".", "repo": repo, "ref": "main", "role": "owner", "job": "", "guide": "old"}
    team, data = jin_team(lanes, {"pin": record})
    with pytest.raises(SystemExit, match=r"lane 'pin'.*jin_checks\.unit"):
        runtime_codeteam.render_roles(team, data)
    assert not list((team.home / "roles").glob("*.md"))


def test_sync_lanes_removes_stale_ids(runtime_codeteam, jin_team):
    lanes = '[[lanes]]\nname = "core"\npath = "."\nowns = ["bin/x"]\n'
    team, data = jin_team(lanes, {"core": {"path": ".", "owns": ["old"], "jin_checks": {"unit": ["stale"]}}},
                          ccjin=False)
    runtime_codeteam.sync_lanes(team, data)
    assert "jin_checks" not in json.loads(team.team_file.read_text())["lanes"]["core"]
    assert "jin_checks" not in data["lanes"]["core"]
