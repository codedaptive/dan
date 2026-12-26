# codechi:test zut
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.team_folder import team_folder
from dan.manifest.reader import loads
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("text,manifest,expected", [
    pytest.param('worktree_root = ""\n', Path("/home/teams/x.toml"), Path("/home/devlop/team-x"), id="empty-root-default"),
    pytest.param('worktree_root = "~/w"\n', Path("/home/teams/x.toml"), Path("/home/w"), id="explicit-root"),
    pytest.param('worktree_root = "rel/x"\n', Path("/home/teams/x.toml"), None, id="relative-root"),
])
def test_team_folder(text, manifest, expected):
    ctx = Session(**hook_inputs({"CODETEAM_MANIFEST": str(manifest)}, cwd="/home"))
    ctx.ports.files.ensure_folder(manifest.parent)
    ctx.ports.files.write_text(manifest, text)
    assert team_folder(ctx, loads(text), manifest) == expected
