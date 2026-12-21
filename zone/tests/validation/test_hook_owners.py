# codechi:test zit
"""The manifest checker and zone guard must grant exactly the same lane access."""
import json
from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.manifest.reader import loads
from dan.paths.walls import refused_by
from dan.testing.hooks import hook_inputs

ROOT = Path(__file__).resolve().parents[3]


def test_hook_owners(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from owner_problems import owner_problems

    text = (ROOT / "teams/codeteam-jj.toml").read_text()
    manifest = loads(text)
    lanes = {lane["name"]: lane for lane in manifest["lanes"]}
    hooks = ["lib/dan/hooks/zone_guard/main.py", "lib/dan/hooks/new_guard/check.py",
             "lib/dan/program/hooks.py", "bin/worktree-warm", "lib/dan/testing/hooks.py",
             "lib/dan/testing/request.py", "share/claude-hooks/zone-guard.py",
             "tests/program/test_hook_entries.py", "tests/runtime/test_zone_restart_refuse.py",
             "tests/runtime/integration/test_zone_guard_shell_writes.py",
             "zone/tests/test_zone_guard_decisions.py", "zone/tests/hook_cases/zone-guard.json",
             "zone/tests/validation/test_hook_decisions.py", "zone/tests/validation/test_hook_owners.py"]
    shared = ["lib/dan/ports/hooks.py", "lib/dan/adapters/git.py", "lib/dan/paths/walls.py"]
    assert owner_problems(manifest, hooks + shared) == []
    for name, own, other in (("hooks", hooks, shared), ("shared", shared, hooks)):
        assert owner_problems({"lanes": [lanes[name]]}, own) == []
        ctx = Session(**hook_inputs(dict(CODETEAM_SESSION=name, CODETEAM_ZONE=".",
                                       CODETEAM_SWT=f"/home/devlop/team-x/workcrews/{name}/repo",
                                       CODETEAM_MANIFEST="/team.toml")))
        files = ctx.ports.files
        files.write("/team.toml", text)
        files.ensure_folder(ctx.TEAM_ROOT / "team")
        files.write(ctx.TEAM_ROOT / "team/team.json", json.dumps({"lanes": lanes}))
        walls = lane_rule(ctx)
        for path in own:
            assert refused_by(path, walls) is None, path
        for path in other:
            assert refused_by(path, walls) == ("shared" if name == "hooks" else "hooks"), path
