"""The loop's hourly backup job sweeps whether or not it pushes (D464, Orc-Codeteam-jj #4286). For a v2 team cron's
sweep leaves branches to this job (D452), so with backup off, no origin or backup_min 0 the job still starts, with
nothing to push. The job's shell script and v1's git are faked here; test_backup_branches.py runs them for real."""
import subprocess
from types import SimpleNamespace

import pytest

from conftest import FakeTeam
from codeteam2.scheduler import Runtime
from codeteam2.team import CT_HOME, v1

PRODUCTION_MANIFEST = str(CT_HOME / "teams" / "fake.toml")       # a team cron's sweep covered
HOUR = 3600


def job(tmp_path, monkeypatch, *, backup, backup_min=60, origin=True, manifest=PRODUCTION_MANIFEST):
    """A Runtime whose backup job is caught: started holds (refspecs, CT_MANIFEST) per job, gits v1's git calls."""
    team = FakeTeam(tmp_path, [])
    team.t = SimpleNamespace(repo=tmp_path, backup=backup)
    team.backup_min, team.manifest = backup_min, manifest
    rt = Runtime(team, log=lambda line: None, herdr=object(), store=object(), transport=object())
    rt.backup_branches = lambda: ["lane/a"]
    gits, started = [], []
    monkeypatch.setattr(v1, "git", lambda repo, *args, check=True: gits.append(args) or SimpleNamespace(
        returncode=0 if origin else 2, stdout="", stderr=""))
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **kw: started.append((argv[4:], kw["env"]["CT_MANIFEST"])))
    return rt, started, gits


@pytest.mark.parametrize("backup, origin, backup_min, manifest, times, expected, expected_gits, empty_state", [
    pytest.param(True, True, 60, PRODUCTION_MANIFEST, (10 ** 6,),
                 [(["refs/heads/lane/a:refs/heads/lane/a"], PRODUCTION_MANIFEST)],
                 [("remote", "get-url", "origin")], False, id="push-and-sweep"),
    pytest.param(False, True, 60, PRODUCTION_MANIFEST, (10 ** 6,), [([], PRODUCTION_MANIFEST)], [], False,
                 id="off-sweep"),
    pytest.param(True, False, 60, PRODUCTION_MANIFEST, (10 ** 6,), [([], PRODUCTION_MANIFEST)], None, False,
                 id="no-origin-sweep"),
    pytest.param(True, True, 0, PRODUCTION_MANIFEST, (10 ** 6, 10 ** 6 + HOUR - 1, 10 ** 6 + HOUR),
                 [([], PRODUCTION_MANIFEST)] * 2, [], False, id="hourly-sweep"),
    pytest.param(False, True, 60, "/elsewhere/teams/jj.toml", (10 ** 6,), [], None, True, id="outside-teams"),
])
def test_backup_sweep(tmp_path, monkeypatch, backup, origin, backup_min, manifest, times,
                      expected, expected_gits, empty_state):
    rt, started, gits = job(tmp_path, monkeypatch, backup=backup, origin=origin, backup_min=backup_min,
                            manifest=manifest)
    st = {}
    for now in times:
        rt.backup(st, now)
    assert started == expected
    if expected_gits is not None:
        assert gits == expected_gits
    if empty_state:
        assert st == {}
