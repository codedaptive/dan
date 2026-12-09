"""The v5.5 session PATH and launch script for a manifest written to disk."""

ON = {"land": {"v55": True, "history": "ccwuji"}}


def test_session_path_head_v55_on(runtime_codeteam, team, set_manifest):
    set_manifest(team, ON)
    assert runtime_codeteam.session_path_head(team) == [f"{runtime_codeteam.TOOL_DIR}/bin"]


def test_launch_v55(runtime_codeteam, team, calls, set_manifest, launch):
    set_manifest(team, ON)
    team.env = {"JJ_CONFIG": "/x/jj.toml"}
    lines = launch(runtime_codeteam, team).splitlines()
    path = "/usr/bin:/bin"
    for line in lines:
        if line.startswith('export PATH="') and line.endswith(':$PATH"'):
            path = line[len('export PATH="'):-len('$PATH"')] + path
    assert path.split(":")[:2] == [f"{runtime_codeteam.TOOL_DIR}/bin", "/opt/homebrew/bin"]
    assert not any(argv[:1] == [f"{runtime_codeteam.TOOL_DIR}/bin/codeteam-land"] for argv in calls)
    assert "unset JJ_CONFIG" not in lines
    assert "export JJ_CONFIG='/x/jj.toml'" in lines
