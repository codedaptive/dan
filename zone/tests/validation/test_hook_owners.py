# codechi:test zit
"""The manifest checker and zone guard must grant exactly the same lane access."""
from dan.paths.env_name import env_name
import json
from pathlib import Path

from dan.hooks.session import Session
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.manifest.reader import loads
from dan.paths.patterns import lane_area, path_matches
from dan.paths.walls import refused_by
from dan.testing.hooks import hook_inputs

ROOT = Path(__file__).resolve().parents[3]
HOOKS = ["lib/dan/hooks/zone_guard/main.py", "lib/dan/program/hooks.py", "bin/worktree-warm",
         "lib/dan/testing/hooks.py", "lib/dan/testing/request.py", "share/claude-hooks/zone-guard.py",
         "tests/program/test_hook_entries.py", "tests/runtime/integration/test_zone_restart_refuse.py",
         "tests/runtime/integration/test_zone_guard_shell_writes.py",
         "zone/tests/test_zone_guard_decisions.py", "zone/tests/hook_cases/zone-guard.json",
         "zone/tests/validation/test_hook_owners.py"]
SHARED = ["lib/dan/ports/hooks.py", "lib/dan/adapters/git.py", "lib/dan/paths/walls.py"]


def test_hook_owner_problems():
    manifest = loads((ROOT / "teams/codeteam-jj.toml").read_text())
    areas = [("orchestrator", [str(p).strip("/") for p in manifest.get("orchestrator_owns", [])])]
    areas += [(lane["name"], lane_area(lane)) for lane in manifest["lanes"]]
    for name, own in (("hooks", HOOKS), ("shared", SHARED)):
        for path in own:
            assert [n for n, area in areas if any(path_matches(path, p) for p in area)] == [name], path


def test_hook_owners():
    text = (ROOT / "teams/codeteam-jj.toml").read_text()
    manifest = loads(text)
    lanes = {lane["name"]: lane for lane in manifest["lanes"]}
    for name, own, other in (("hooks", HOOKS, SHARED), ("shared", SHARED, HOOKS)):
        ctx = Session(**hook_inputs(dict(**{env_name('CODETEAM_SESSION'): name}, **{env_name('CODETEAM_ZONE'): "."},
                                       **{env_name('CODETEAM_SWT'): f"/home/devlop/team-x/workcrews/{name}/repo"},
                                       **{env_name('CODETEAM_MANIFEST'): "/team.toml"})))
        files = ctx.ports.files
        files.write("/team.toml", text)
        files.ensure_folder(ctx.TEAM_ROOT / "team")
        files.write(ctx.TEAM_ROOT / "team/team.json", json.dumps({"lanes": lanes}))
        walls = lane_rule(ctx)
        for path in own:
            assert refused_by(path, walls) is None, path
        for path in other:
            assert refused_by(path, walls) == ("shared" if name == "hooks" else "hooks"), path
