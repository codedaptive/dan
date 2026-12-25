# codechi:test zit
from pathlib import Path
import subprocess

import pytest


def test_backup_push_private(mirror_team):
    session, team, git, origin, private, refs = mirror_team
    sha = git("rev-parse", "lane/cli")
    session.backup(team, "lane/cli")
    assert refs(private) == {"refs/backup/lane/cli": sha}
    assert refs(origin) == {}


@pytest.mark.parametrize("dry_run", [False, True], ids=["real", "dry-run"])
def test_backup_sweep(mirror_team, dry_run):
    session, team, git, origin, private, refs = mirror_team
    first = git("rev-parse", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "second")
    second = git("rev-parse", "HEAD")
    git("push", "-q", "origin", f"{first}:refs/backup/matched",
        f"{first}:refs/backup/missing", f"{first}:refs/backup/differs", f"{first}:refs/backup/zone/1.x/cli")
    git("push", "-q", str(private), f"{first}:refs/backup/matched", f"{second}:refs/backup/differs")
    before_origin, before_private = refs(origin), refs(private)
    command = [str(Path(__file__).resolve().parents[3] / "bin" / "codeteam"),
               "backup-sweep", str(team.manifest)]
    result = subprocess.run(command + (["--dry-run"] if dry_run else []), capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    output = result.stdout.splitlines()
    assert "  kept refs/backup/differs on origin: differs in backup" in output
    if dry_run:
        assert refs(origin) == before_origin
        assert refs(private) == before_private
        assert "  would delete refs/backup/matched from origin" in output
        assert "  would copy refs/backup/missing to backup, then delete it from origin" in output
        assert "  would copy refs/backup/zone/1.x/cli to backup; kept on origin" in output
    else:
        assert refs(origin) == {"refs/backup/differs": first, "refs/backup/zone/1.x/cli": first}
        assert refs(private) == {"refs/backup/matched": first, "refs/backup/missing": first,
                                 "refs/backup/differs": second, "refs/backup/zone/1.x/cli": first}
        assert "  deleted refs/backup/matched from origin" in output
        assert "  deleted refs/backup/missing from origin" in output
        assert "  copied refs/backup/zone/1.x/cli to backup; kept on origin" in output
    assert not any("zone/1.x/cli" in line and "delete" in line for line in output)


@pytest.mark.parametrize("settings", [
    'mirror_remote = "origin"',
    'mirror_remote = "backup"\nlocal_only = true',
], ids=["origin", "local-only"])
def test_backup_pushes_nothing(mirror_team, settings):
    session, team, git, origin, private, refs = mirror_team
    team.manifest.write_text(team.manifest.read_text().replace(
        'mirror_remote = "backup"', settings))
    team = session.Team(team.manifest)
    session.backup(team, "lane/cli")
    assert refs(origin) == {}
    assert refs(private) == {}
