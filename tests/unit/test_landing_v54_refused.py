# codechi:test zut
import pytest
from dan.failures.parse_fault_line import parse_fault_line
from dan.landing.shared.records import team_type
from dan.paths.fault_log import fault_log_path
from dan.testing.landing_folders import memory


@pytest.mark.parametrize("land,refused,repo", [
    ("enabled = true\nv55 = false", True, True),
    ("enabled = true\nv55 = 1", True, True),
    ('enabled = true\nv55 = "true"', True, True),
    ("enabled = true", False, True),
    ("enabled = true\nv55 = false", True, False),
], ids=["refused", "integer-refused", "string-refused", "accepted", "no-repo-refused"])
def test_team_manifest_v54_refusal(land, refused, repo, capsys):
    ports = memory()
    ports.home = ports.files.home
    home = ports.home
    ports.files.ensure_folder(home)
    ports.files.write_text(home / "m.toml", ('repo = "~/repo"\n' if repo else '') + 'worktree_root = "~/worktrees"\n[land]\n' + land)
    ports.files.symlink(home / "link.toml", "m.toml")
    fault_log = fault_log_path(ports.home)
    if refused:
        from dan.landing.shared.v54_refused import V54Refused

        line = "v5.4 landing no longer exists; remove v55 = false"
        with pytest.raises(V54Refused) as exc:
            team_type(ports)("~/link.toml", create=True)
        assert isinstance(exc.value, SystemExit)
        assert exc.value.code == 5
        assert exc.value.line == line
        assert capsys.readouterr().err == line + "\n"
        assert all(not ports.files.exists(home / "worktrees" / "land" / name)
                   for name in ("queue", "reviews", "wo"))
        assert ports.files.exists(fault_log)
        lines = ports.files.read_text(fault_log).splitlines()
        assert len(lines) == 1
        record = parse_fault_line(lines[0])
        assert record is not None
        assert (record.tool, record.version, record.reason, record.folder, record.minutes_lost) == (
            "ccdan", "5.5", "v54-refused", str(home / "m.toml"), 0)
    else:
        team = team_type(ports)("~/link.toml", create=True)
        assert team.v55 is True
        assert capsys.readouterr().err == ""
        assert not ports.files.exists(fault_log)
