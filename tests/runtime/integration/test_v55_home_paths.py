import json
import shlex

import pytest


def test_v55_home_paths_render(runtime_codeteam, home_paths_team):
    fixture = home_paths_team
    team = fixture.team
    runtime_codeteam.render_roles(team, {"lanes": fixture.lanes})
    script = runtime_codeteam.write_launch_script(
        team, "orc", team.repo, "Orc-P", "", team.home / "roles/orc.md", "", "model", "sid", False
    ).read_text()
    command = next(line for line in script.splitlines() if line.startswith(str(fixture.home / "bin/claude")))
    args = shlex.split(command)
    settings = json.loads(args[args.index("--settings") + 1])
    roles = [path.read_text() for path in (team.home / "roles").glob("*.md")]
    assert len(roles) == 3
    for output in [*roles, script, json.dumps(settings)]:
        assert "/Users/bob" not in output
    environment = " ".join(settings["autoMode"]["environment"])
    for token in (fixture.home / "devlop/.repos", fixture.home / "devlop/team-*",
                  fixture.tools / "bin/codeteam", fixture.tools / "bin/codeteam-land"):
        assert str(token) in environment
    for token in ("/devlop/codeteam/", "saved/"):
        assert token not in environment
    for token in (fixture.home / "devlop/repo", fixture.home / "devlop/team-p", fixture.tools / "bin/codeteam"):
        assert str(token) in "\n".join(roles)
    assert str(fixture.home / "bin/wrapper") in script


@pytest.mark.parametrize("reader,expected", [
    pytest.param("manifest", "team.toml", id="manifest"),
    pytest.param("repo", "devlop/repo", id="repo"),
    pytest.param("root", "devlop/team-p", id="root"),
    pytest.param("home", "devlop/team-p/team", id="home"),
    pytest.param("claude_source", "claude-source", id="claude-source"),
    pytest.param("assistant", "helper", id="assistant-home"),
    pytest.param("lane", "lane-cwd", id="lane-cwd"),
    pytest.param("env", "bin/wrapper", id="env"),
])
def test_v55_home_paths_manifest_readers(runtime_codeteam, home_paths_team, reader, expected):
    team = home_paths_team.team
    values = {
        "manifest": team.manifest,
        "repo": team.repo,
        "root": team.root,
        "home": team.home,
        "claude_source": team.claude_source,
        "assistant": team.assistant_cwd("helper"),
        "lane": runtime_codeteam.lane_cwd(team, "runtime", home_paths_team.lanes["runtime"]),
        "env": team.expand(team.env["RUSTC_WRAPPER"]),
    }
    assert str(values[reader]) == str(home_paths_team.home / expected)
