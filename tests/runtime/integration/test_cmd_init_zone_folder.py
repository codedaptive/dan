"""cmd_init on a real v5.5 team: a zone-folder lane's missing zone folder stays missing, and an existing zone folder
that is a git worktree without a .claude leaves init holding codeteam's .claude, its agents linked to the team's claude
home."""
import os
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("workspace", [False, True], ids=["zone-folder-missing", "zone-folder-workspace"])
def test_cmd_init_v55_zone_folder(runtime_codeteam, v55_zone_team, workspace):
    t = v55_zone_team.team
    if workspace:
        v55_zone_team.workspace(ours=False)

    runtime_codeteam.cmd_init(t, SimpleNamespace(all_lanes=False, lanes="runtime", dry_run=False))

    claude = v55_zone_team.zone / ".claude"
    if not workspace:
        assert not (v55_zone_team.root / "zwt").exists()
        return
    assert (claude / ".gitignore").read_text() == "*\n"
    assert os.readlink(claude / "agents") == str(v55_zone_team.root / "team" / "claude" / "agents")
