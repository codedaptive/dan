# codechi:test zit
import pytest

from dan.runtime.doors.entries.check_team import check_team


@pytest.mark.parametrize("name, kind, lane, argv", [
    pytest.param("team-links", "dir", "runtime", [], id="team-links"),
    pytest.param(".codeteam-hosts.json", "file", "runtime", [], id="hosts"),
    pytest.param(".repos", "dir", None, [], id="allowed-repos"),
    pytest.param(".codeteam-mail-outbox", "dir", "shared", [], id="outbox"),
    pytest.param("ddfactory", "dir", "hooks", [], id="ddfactory"),
    pytest.param("sandbox", "dir", "loop", [], id="sandbox"),
    pytest.param("team-links", "link", "runtime", [], id="dangling-link"),
    pytest.param("dan-team", "dir", None, [], id="allowed-dan-team"),
    pytest.param("tao", "dir", None, [], id="allowed-tao"),
    pytest.param("wuji", "dir", None, [], id="allowed-wuji"),
    pytest.param("jin", "dir", None, [], id="allowed-jin"),
    pytest.param("prebuilt", "dir", None, [], id="allowed-prebuilt"),
    pytest.param("moot-backporter", "dir", None, [], id="allowed-moot-backporter"),
    pytest.param(None, None, None, [], id="empty"),
    pytest.param("team-links", "dir", "runtime", ["alpha", "beta"], id="two-teams"),
])
def test_check_team_devlop_root(tmp_path, monkeypatch, capsys, name, kind, lane, argv):
    home = tmp_path / "home"
    devlop = home / "devlop"
    devlop.mkdir(parents=True)
    root = tmp_path / "root"
    (root / "teams").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    if kind == "dir":
        (devlop / name).mkdir()
    elif kind == "file":
        (devlop / name).write_text("{}")
    elif kind == "link":
        (devlop / name).symlink_to(devlop / "missing-target")

    result = check_team(root, argv)
    lines = capsys.readouterr().out.splitlines()
    fixes = [line for line in lines if line.startswith("  FIX ") and str(devlop) in line]
    if lane is None:
        assert fixes == []
    else:
        assert len(fixes) == 1
        assert str(devlop / name) in fixes[0]
        assert lane in fixes[0]
    for team in argv:
        assert any(line.startswith("  FIX ") and str(root / "teams" / f"{team}.toml") in line
                   for line in lines)
    assert result == (1 if lane is not None or argv else 0)
