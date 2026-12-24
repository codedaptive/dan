# codechi:test zut
import pytest

from dan.paths.backup_target import backup_target


@pytest.mark.parametrize("host, mirror, origin, remotes, expected, blocked, token", [
    pytest.param("omega.local", None, "git@github.com:o/ting.git", {}, "/Volumes/ColdStorage/backups/ting-backup.git", False, "", id="local"),
    pytest.param("alpha", None, "git@github.com:o/ting.git", {}, "omega:/Volumes/ColdStorage/backups/ting-backup.git", False, "", id="ssh"),
    pytest.param("alpha", "none", "git@github.com:o/ting.git", {}, "", False, "", id="off"),
    pytest.param("alpha", "", "git@github.com:o/ting.git", {}, "omega:/Volumes/ColdStorage/backups/ting-backup.git", False, "", id="blank"),
    pytest.param("alpha", "origin", "git@github.com:o/ting.git", {}, "", True, "origin", id="origin"),
    pytest.param("alpha", "backup", "git@github.com:o/ting.git", {"backup": "git@github.com:o/ting.git"}, "", True, "backup mirror has the same URL", id="remote-same"),
    pytest.param("alpha", "backup", "git@github.com:o/ting.git", {"backup": "git@github.com:o/backup.git"}, "backup", False, "", id="remote-different"),
    pytest.param("alpha", "backup", "git@github.com:o/ting.git", {}, "", True, "backup", id="remote-missing"),
    pytest.param("alpha", "backups/ting.git", "git@github.com:o/ting.git", {}, "", True, "backups/ting.git", id="relative-path"),
    pytest.param("alpha", "/repos/ting.git", "/repos/ting.git", {}, "", True, "backup mirror has the same", id="path-same"),
    pytest.param("alpha", "/repos/backup.git", "/repos/ting.git", {}, "/repos/backup.git", False, "", id="path-different"),
    pytest.param("alpha", "git@github.com:o/ting.git", "git@github.com:o/ting.git", {}, "", True, "same URL as origin", id="url-same"),
    pytest.param("alpha", "git@github.com:o/backup.git", "git@github.com:o/ting.git", {}, "git@github.com:o/backup.git", False, "", id="url-different"),
    pytest.param("alpha", "git@github.com:Org/Repo.git", "https://github.com/org/repo", {}, "", True, "the same URL as origin", id="scp-https-same"),
    pytest.param("alpha", "git@github.com:Org/Repo", "ssh://deploy@GITHUB.com:22/org/repo.git", {}, "", True, "backup mirror has the same URL as origin", id="scp-ssh-user-port-same"),
    pytest.param("alpha", "https://github.com/o/ting.git", "https://github.com/o/ting", {}, "", True, "the backup mirror has the same URL", id="git-suffix-same"),
    pytest.param("alpha", "https://github.com/o/ting/", "https://github.com/o/ting", {}, "", True, "mirror has the same URL", id="url-trailing-slash-same"),
    pytest.param("alpha", "HTTPS://GitHub.com/ORG/REPO/", "https://github.com/org/repo", {}, "", True, "same URL as origin.", id="url-case-insensitive"),
    pytest.param("alpha", "https://github.com/o/ting", "https://gitlab.com/o/ting", {}, "https://github.com/o/ting", False, "", id="different-host"),
    pytest.param("alpha", "git@github.com:p/ting.git", "https://github.com/o/ting", {}, "git@github.com:p/ting.git", False, "", id="different-owner"),
    pytest.param("alpha", "https://github.com/o/backup", "https://github.com/o/ting", {}, "https://github.com/o/backup", False, "", id="different-name"),
    pytest.param("alpha", "alpha:/x/y.git", "alpha:/z/y.git", {}, "alpha:/x/y.git", False, "", id="host-path-different-dirs"),
    pytest.param("alpha", "alpha:/x/y.git/", "alpha:/x/y.git", {}, "", True, "mirror has the same URL as origin.", id="host-path-trailing-slash-same"),
    pytest.param("alpha", "/repos/ting.git/", "/repos/ting.git", {}, "", True, "the backup mirror has the same URL as origin.", id="local-path-trailing-slash-same"),
    pytest.param("alpha", "/repos/a.git", "/repos/b.git", {}, "/repos/a.git", False, "", id="local-path-different"),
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
