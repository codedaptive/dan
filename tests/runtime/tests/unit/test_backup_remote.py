# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.model.process import Result
from dan.runtime.backup_remote import backup_remote
from dan.testing.runtime import runtime_ports


@pytest.mark.parametrize("team_values, create, repo_exists", [
    pytest.param({}, True, True, id="missing-mirror-attribute"),
    pytest.param({"mirror_remote": None}, False, False, id="missing-repo-read"),
    pytest.param({"mirror_remote": "none"}, True, True, id="none"),
])
def test_backup_remote(team_values, create, repo_exists, shared_files):
    ports = runtime_ports(shared_files)
    ports.proc.programs["git"] = lambda request: (0, Result(128))
    ports.proc.programs["hostname"] = lambda request: (0, Result(0, b"omega.local\n"))
    team = SimpleNamespace(repo=Path("/repo"), **team_values)
    if repo_exists:
        ports.files.ensure_folder(team.repo)

    assert backup_remote(ports, team, create=create) == ("", "")
    assert not ports.proc.processes


@pytest.mark.parametrize("mirror_remote, host, expected", [
    pytest.param("", b"omega.local\n", "/Volumes/ColdStorage/backups/ting-backup.git", id="blank"),
    pytest.param("", b"alpha\n", "omega:/Volumes/ColdStorage/backups/ting-backup.git", id="ssh"),
])
def test_backup_remote_default(mirror_remote, host, expected, shared_files):
    ports = runtime_ports(shared_files)
    ports.proc.programs["git"] = lambda request: (0, Result(0, b"git@github.com:o/ting.git\n"))
    ports.proc.programs["hostname"] = lambda request: (0, Result(0, host))
    ports.files.ensure_folder(Path("/repo"))
    ports.files.ensure_folder(Path("/Volumes/ColdStorage/backups/ting-backup.git"))
    team = SimpleNamespace(repo=Path("/repo"), mirror_remote=mirror_remote)

    assert backup_remote(ports, team, create=False) == (expected, "")


@pytest.mark.parametrize("stderr", [
    pytest.param(b"fatal: unable to access 'https://user:s3cr3t@host/o/r.git/': denied",
                 id="init-failure-credentials"),
])
def test_backup_remote_init_failure(stderr, shared_files):
    ports = runtime_ports(shared_files)
    ports.proc.programs["git"] = lambda request: (
        0, Result(1, stderr=stderr) if request.argv[3] == "init"
        else Result(0, b"git@github.com:o/ting.git\n")
    )
    ports.proc.programs["hostname"] = lambda request: (0, Result(0, b"omega.local\n"))
    team = SimpleNamespace(repo=Path("/repo"), mirror_remote=None)
    target, reason = backup_remote(ports, team)
    assert target == ""
    assert reason == "Cannot create backup mirror /Volumes/ColdStorage/backups/ting-backup.git: fatal: unable to access 'https://host/o/r.git/': denied"
    assert "s3cr3t" not in reason
