# codechi:test zut
import pytest

from dan.runtime.backup_target import backup_target


@pytest.mark.parametrize("host, mirror, origin, remotes, expected, blocked, token", [
    pytest.param("omega.local", None, "git@github.com:o/ting.git", {}, "/Volumes/ColdStorage/backups/ting-backup.git", False, "", id="local"),
    pytest.param("alpha", None, "git@github.com:o/ting.git", {}, "omega:/Volumes/ColdStorage/backups/ting-backup.git", False, "", id="ssh"),
    pytest.param("alpha", "", "git@github.com:o/ting.git", {}, "", False, "", id="off"),
    pytest.param("alpha", "origin", "git@github.com:o/ting.git", {}, "", True, "origin", id="origin"),
    pytest.param("alpha", "backup", "git@github.com:o/ting.git", {"backup": "git@github.com:o/ting.git"}, "", True, "", id="remote-same"),
    pytest.param("alpha", "backup", "git@github.com:o/ting.git", {"backup": "git@github.com:o/backup.git"}, "backup", False, "", id="remote-different"),
    pytest.param("alpha", "backup", "git@github.com:o/ting.git", {}, "", False, "", id="remote-missing"),
    pytest.param("alpha", "/repos/ting.git", "/repos/ting.git", {}, "", True, "", id="path-same"),
    pytest.param("alpha", "/repos/backup.git", "/repos/ting.git", {}, "/repos/backup.git", False, "", id="path-different"),
    pytest.param("alpha", "git@github.com:o/ting.git", "git@github.com:o/ting.git", {}, "", True, "", id="url-same"),
    pytest.param("alpha", "git@github.com:o/backup.git", "git@github.com:o/ting.git", {}, "git@github.com:o/backup.git", False, "", id="url-different"),
])
def test_backup_target(host, mirror, origin, remotes, expected, blocked, token):
    target, reason = backup_target(mirror, "ting", origin, remotes, host)
    assert target == expected
    if blocked:
        assert reason.strip()
        assert len(reason.splitlines()) == 1
        assert token in reason
    else:
        assert reason == ""
