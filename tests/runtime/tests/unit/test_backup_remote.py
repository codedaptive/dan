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
