import os
from codeteam2.plugin_ports import plugin_ports
import stat

import pytest

from dan.plugin.add_team import add_team
from dan.plugin.configured_teams import EXAMPLE_CONFIG
from conftest import integration_module

pytestmark = integration_module


@pytest.fixture(autouse=True)
def isolate_plugin_config(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("HERDR_PLUGIN_CONFIG_DIR", str(tmp_path / "plugin-config"))


@pytest.mark.parametrize(
    "initial,manifest,options,wrote,expected",
    [
        pytest.param(
            None, "{root}/x/teams/a.toml", {}, True,
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = false\n',
            id="absent-file-and-parent",
        ),
        pytest.param(
            '# keep this comment\r\n[[team]]\r\nmanifest = "{root}/other.toml"',
            "{root}/x/teams/a.toml", {}, True,
            '# keep this comment\r\n[[team]]\r\nmanifest = "{root}/other.toml"\n'
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = false\n',
            id="other-team-without-final-newline",
        ),
        pytest.param(
            '# keep this comment\n[[team]]\nmanifest = "{root}/other.toml"\n',
            "{root}/x/teams/a.toml", {}, True,
            '# keep this comment\n[[team]]\nmanifest = "{root}/other.toml"\n'
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = false\n',
            id="other-team-with-final-newline",
        ),
        pytest.param(
            EXAMPLE_CONFIG, "{root}/x/teams/a.toml", {}, True,
            EXAMPLE_CONFIG + '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = false\n',
            id="commented-example",
        ),
        pytest.param(
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = true\n',
            "{root}/x/teams/a.toml", {}, False,
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = true\n',
            id="already-present-absolute",
        ),
        pytest.param(
            '[[team]]\nmanifest = "~/x/teams/a.toml"\nautostart = true\n',
            "{root}/x/teams/a.toml", {}, False,
            '[[team]]\nmanifest = "~/x/teams/a.toml"\nautostart = true\n',
            id="present-entry-uses-home",
        ),
        pytest.param(
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = true\n',
            "~/x/teams/a.toml", {}, False,
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = true\n',
            id="present-argument-uses-home",
        ),
        pytest.param(
            None, "~/x/teams/a.toml", {"autostart": True}, True,
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = true\n',
            id="autostart-and-expanded-manifest",
        ),
        pytest.param(
            None, "x/teams/a.toml", {}, True,
            '[[team]]\nmanifest = "{root}/x/teams/a.toml"\nautostart = false\n',
            id="relative-manifest",
        ),
    ],
)
def test_add_team(tmp_path, monkeypatch, initial, manifest, options, wrote, expected):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "new-parent" / "teams.toml"
    if initial is not None:
        path.parent.mkdir()
        path.write_bytes(initial.replace("{root}", str(tmp_path)).encode())

    result = add_team(plugin_ports(), manifest.replace("{root}", str(tmp_path)), path=path, **options)

    assert result is wrote
    assert path.read_bytes() == expected.replace("{root}", str(tmp_path)).encode()


@pytest.mark.parametrize(
    "case",
    [
        "manifest-link-absolute",
        "manifest-link-relative",
        "manifest-link-home",
        "existing-mode-0600",
        "new-mode-0644",
        "config-link",
    ],
)
def test_add_team_filesystem(tmp_path, monkeypatch, case):
    monkeypatch.chdir(tmp_path)
    manifest = tmp_path / "teams" / "a.toml"
    manifest.parent.mkdir()
    if case.startswith("manifest-link-"):
        real_manifest = tmp_path / "real.toml"
        real_manifest.touch()
        manifest.symlink_to(real_manifest)
    argument = {
        "manifest-link-relative": "teams/a.toml",
        "manifest-link-home": "~/teams/a.toml",
    }.get(case, str(manifest))

    path = tmp_path / "plugin" / "teams.toml"
    path.parent.mkdir()
    initial = b"" if case == "new-mode-0644" else b"# existing\n"
    if case == "config-link":
        real_config = tmp_path / "real-config.toml"
        real_config.write_bytes(initial)
        path.symlink_to(real_config)
    elif initial:
        path.write_bytes(initial)
        if case == "existing-mode-0600":
            path.chmod(0o600)

    old_umask = os.umask(0o022)
    try:
        assert add_team(plugin_ports(), argument, path=path) is True
    finally:
        os.umask(old_umask)
    expected = initial + f'[[team]]\nmanifest = "{manifest}"\nautostart = false\n'.encode()
    assert path.read_bytes() == expected
    if case == "config-link":
        assert path.is_symlink()
        assert real_config.read_bytes() == expected
    if case == "existing-mode-0600":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    if case == "new-mode-0644":
        assert stat.S_IMODE(path.stat().st_mode) == 0o644
    assert add_team(plugin_ports(), argument, path=path) is False
    assert path.read_bytes() == expected
