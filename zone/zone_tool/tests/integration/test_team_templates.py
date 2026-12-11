import subprocess

import pytest

from zone_tool.tests.conftest import scratch_env


@pytest.mark.parametrize("template", ["jin_team_template", "fake_team_template"], ids=["jin", "fake"])
@pytest.mark.parametrize(
    ("key", "expected"),
    [
        pytest.param("maintenance.auto", "false", id="maintenance-auto"),
        pytest.param("maintenance.autoDetach", "false", id="maintenance-auto-detach"),
        pytest.param("gc.auto", "0", id="gc-auto"),
        pytest.param("gc.autoDetach", "false", id="gc-auto-detach"),
    ],
)
def test_team_template_disables_git_maintenance(request, tmp_path, template, key, expected):
    repo = request.getfixturevalue(template) / "wo" / "team"
    result = subprocess.run(["git", "config", "--get", key], cwd=repo, env=scratch_env(tmp_path),
                            capture_output=True, text=True)
    assert result.stdout.strip() == expected


@pytest.mark.parametrize(
    ("template", "copying_fixture"),
    [
        pytest.param("jin_team_template", "jin_team", id="jin-team"),
        pytest.param("fake_team_template", "fake_jin_team", id="fake-jin-team"),
        pytest.param("fake_team_template", "fake_owns_team", id="fake-owns-team"),
    ],
)
def test_team_copy_excludes_git_lock(request, tmp_path, template, copying_fixture):
    lock = request.getfixturevalue(template) / "wo" / "team" / ".git" / "objects" / "maintenance.lock"
    lock.write_text("template lock\n")
    try:
        copied = request.getfixturevalue(copying_fixture)
        if copying_fixture == "fake_jin_team":
            repo = copied[0].repo
        elif copying_fixture == "fake_owns_team":
            copied({"unit": ["typecheck"]})
            repo = tmp_path / "wo" / "team"
        else:
            repo = tmp_path / "wo" / "team"
        assert not (repo / ".git" / "objects" / "maintenance.lock").exists()
    finally:
        lock.unlink()
