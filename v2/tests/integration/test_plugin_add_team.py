# codechi:test rit

import pytest

from dan.testing.commands import plugin_inputs
from dan.plugin.add_team import add_team
from dan.plugin.configured_teams import EXAMPLE_CONFIG


@pytest.fixture
def plugin(tmp_path, shared_files):
    return plugin_inputs(files=shared_files, home=tmp_path, cwd=tmp_path)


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
def test_add_team(tmp_path, plugin, initial, manifest, options, wrote, expected):
    files = plugin.files
    path = tmp_path / "new-parent" / "teams.toml"
    if initial is not None:
        files.ensure_folder(path.parent)
        files.write(path, initial.replace("{root}", str(tmp_path)).encode())

    result = add_team(plugin, manifest.replace("{root}", str(tmp_path)), path=path, **options)

    assert result is wrote
    assert files.read_bytes(path) == expected.replace("{root}", str(tmp_path)).encode()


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
def test_add_team_filesystem(tmp_path, plugin, case):
    files = plugin.files
    manifest = tmp_path / "teams" / "a.toml"
    files.ensure_folder(manifest.parent)
    if case.startswith("manifest-link-"):
        real_manifest = tmp_path / "real.toml"
        files.write_text(real_manifest, "")
        files.symlink(manifest, real_manifest)
    # FakeFiles has no process cwd. Bind this relative folder to the same tree.
    files.ensure_folder(".")
    files.symlink("teams", manifest.parent)
    argument = {
        "manifest-link-relative": "teams/a.toml",
        "manifest-link-home": "~/teams/a.toml",
    }.get(case, str(manifest))

    path = tmp_path / "plugin" / "teams.toml"
    files.ensure_folder(path.parent)
    initial = b"" if case == "new-mode-0644" else b"# existing\n"
    if case == "config-link":
        real_config = tmp_path / "real-config.toml"
        files.write(real_config, initial)
        files.symlink(path, real_config)
    elif initial:
        files.write(path, initial)
        if case == "existing-mode-0600":
            files.chmod(path, 0o600)

    assert add_team(plugin, argument, path=path) is True
    expected = initial + f'[[team]]\nmanifest = "{manifest}"\nautostart = false\n'.encode()
    assert files.read_bytes(path) == expected
    if case == "config-link":
        assert files.is_link(path)
        assert files.read_bytes(real_config) == expected
    if case == "existing-mode-0600":
        assert files.info(path).mode & 0o777 == 0o600
    if case == "new-mode-0644":
        assert files.info(path).mode & 0o777 == 0o644
    assert add_team(plugin, argument, path=path) is False
    assert files.read_bytes(path) == expected


def test_register_defaults_autostart_false(tmp_path, monkeypatch):
    from codeteam2.plugin_ports import register

    monkeypatch.setenv("HERDR_PLUGIN_CONFIG_DIR", str(tmp_path / "plugin"))
    monkeypatch.setenv("HOME", str(tmp_path))
    manifest = tmp_path / "team.toml"
    register(manifest)
    assert (tmp_path / "plugin" / "teams.toml").read_text() == (
        f'[[team]]\nmanifest = "{manifest}"\nautostart = false\n'
    )
