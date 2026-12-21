# codechi:test zit
"""An explicit submission class takes precedence over the worktree class."""
import pytest
from dan.zone.parse_submit import parse_submit


@pytest.mark.parametrize("job_class", ["dev", "full"])
def test_submit_ignores_tree_class(zone_ports, job_class):
    zone_ports.env = {}
    git_dir = zone_ports.cwd / ".git"
    zone_ports.files.ensure_folder(git_dir)
    zone_ports.files.write_atomic(git_dir / "codeteam-class", "pre\n")
    assert parse_submit(["--class", job_class, "--", "true"], ports=zone_ports)["class"] == job_class
