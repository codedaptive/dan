"""The v5.5 session PATH and launch script for a manifest written to disk and read back through the shared history
reader."""

import pytest


ON = {"land": {"v55": True}}


@pytest.mark.parametrize(
    "manifest,expected",
    [
        ({"land": {"v55": True, "history": "ccwuji"}}, ["bin"]),
        ({"land": {"v55": True}}, ["share/jj-wrapper", "bin"]),
        ({"land": {"v55": True, "history": "jj"}}, ["share/jj-wrapper", "bin"]),
    ],
    ids=["ccwuji", "jj-absent", "jj-explicit"],
)
def test_session_path_head_v55_on(runtime_codeteam, team, set_manifest, manifest, expected):
    set_manifest(team, manifest)
    assert runtime_codeteam.session_path_head(team) == [f"{runtime_codeteam.TOOL_DIR}/{part}" for part in expected]


@pytest.mark.parametrize(
    "manifest,with_jj_config,path_head",
    [
        (ON, False, ["share/jj-wrapper", "bin"]),
        (ON, True, ["share/jj-wrapper", "bin"]),
        ({"land": {"v55": True, "history": "ccwuji"}}, True, ["bin"]),
    ],
    ids=["default", "jj-config", "ccwuji"],
)
def test_launch_v55(runtime_codeteam, team, calls, set_manifest, launch, jj_calls, manifest, with_jj_config,
                    path_head):
    set_manifest(team, manifest)
    if with_jj_config:
        team.env = {"JJ_CONFIG": "/x/jj.toml"}
    lines = launch(runtime_codeteam, team).splitlines()
    path = "/usr/bin:/bin"
    for line in lines:
        if line.startswith('export PATH="') and line.endswith(':$PATH"'):
            path = line[len('export PATH="'):-len('$PATH"')] + path
    expected = [f"{runtime_codeteam.TOOL_DIR}/{part}" for part in path_head] + ["/opt/homebrew/bin"]
    assert path.split(":")[:len(expected)] == expected
    if manifest["land"].get("history") == "ccwuji":
        assert "jj-wrapper" not in path
    if with_jj_config:
        assert not any(line.startswith("export JJ_CONFIG=") for line in lines)
        assert "unset JJ_CONFIG" in lines
        assert lines.index("unset JJ_CONFIG") > max(i for i, line in enumerate(lines) if line.startswith('export PATH='))
    assert jj_calls(calls) == [[f"{runtime_codeteam.TOOL_DIR}/bin/codeteam-land", str(team.manifest), "jj-config"]]
