"""A rebased request's widen state excludes newer zone files."""
import json
import os

import pytest

from dan.program.zone import zone_ports
from dan.zone.widen_request import widen_state


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="requires CODETEAM_TEST_GROUP=integration",
)


def test_widen_state_excludes_rebased_zone_files(seam_repo, tmp_path):
    repo, git, ccwuji = seam_repo
    zone = tmp_path / "team" / "zone"
    folder = tmp_path / "team" / "wo" / "a" / "r1"
    folder.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "zone", "a", str(zone), "--actor", "test")
    ccwuji(repo, "folder", "request", "a", "r1", str(folder), "--paths", "a", "--actor", "test")
    boundary = git(folder, "git", "rev-parse", "HEAD")
    land = tmp_path / "team" / "land" / "wo" / "r1.json"
    land.parent.mkdir(parents=True)
    land.write_text(json.dumps({"zone": "a", "zone_boundary": boundary}))

    (folder / "a" / "own").write_text("own\n")
    git(folder, "git", "add", "a/own")
    git(folder, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "own")
    (zone / "a" / "zone-only").write_text("zone\n")
    git(zone, "git", "add", "a/zone-only")
    git(zone, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "zone")
    git(folder, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "rebase", "refs/heads/zone/a")

    assert widen_state(folder, ports=zone_ports())[1]["own_files"] == ["a/own"]
