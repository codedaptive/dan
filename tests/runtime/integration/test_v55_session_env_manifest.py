"""The v5.5 session PATH and launch script for a manifest written to disk."""

import pytest


ON = {"land": {"v55": True, "history": "ccwuji"}}


def test_session_path_head_v55_on(runtime_codeteam, team, set_manifest):
    set_manifest(team, ON)
    assert runtime_codeteam.session_path_head(team) == [f"{runtime_codeteam.TOOL_DIR}/bin"]


@pytest.mark.parametrize(
    "manifest,with_jj_config",
    [(ON, False), (ON, True)],
    ids=["ccwuji", "ccwuji-jj-config"],
)
def test_launch_v55(runtime_codeteam, team, calls, set_manifest, launch, manifest, with_jj_config):
    set_manifest(team, manifest)
    if with_jj_config:
        team.env = {"JJ_CONFIG": "/x/jj.toml"}
    lines = launch(runtime_codeteam, team).splitlines()
    path = "/usr/bin:/bin"
    for line in lines:
        if line.startswith('export PATH="') and line.endswith(':$PATH"'):
            path = line[len('export PATH="'):-len('$PATH"')] + path
    assert path.split(":")[:2] == [f"{runtime_codeteam.TOOL_DIR}/bin", "/opt/homebrew/bin"]
    assert not any(argv[:1] == [f"{runtime_codeteam.TOOL_DIR}/bin/codeteam-land"] for argv in calls)
    if with_jj_config:
        assert not any(line.startswith("export JJ_CONFIG=") for line in lines)
        assert "unset JJ_CONFIG" in lines
        assert lines.index("unset JJ_CONFIG") > max(i for i, line in enumerate(lines) if line.startswith('export PATH='))
