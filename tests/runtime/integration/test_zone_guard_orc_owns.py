"""Orc edits through the guard when the manifest names orchestrator-owned paths.

lane_walls belongs to the zone kit, so its stand-in reads orchestrator_owns only from a
manifest and answers orchestrator first. The real walls are exercised by the RIT
in tests/integration/test_orc_package_refusal_real_walls.py.
"""
import runpy
import io
import json
import os
import shutil
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)

HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"


@pytest.fixture
def run_guard(tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    team = home / "devlop/team-product"
    repo = home / "devlop/repo"
    (team / "team").mkdir(parents=True)
    (repo / "crates/cli/src").mkdir(parents=True)
    (repo / ".git").mkdir()
    (repo / "crates/cli/Cargo.toml").touch()
    manifest = team / "team.toml"
    manifest.write_text(
        f"worktree_root = {json.dumps(str(team))}\n"
        f"repo = {json.dumps(str(repo))}\n"
        'orchestrator_owns = ["crates/cli", "scripts"]\n'
    )
    (team / "team/team.json").write_text(json.dumps({"lanes": {
        "orc": {"path": "."}, "cli": {"path": "crates/cli"},
    }}))
    share = tmp_path / "share"
    hooks = share / "claude-hooks"
    hooks.mkdir(parents=True)
    for name in ("zone-guard.py", "zone_guard_own_name.py", "orc_package_refusal.py", "code_package_folder.py"):
        shutil.copyfile(HOOKS / name, hooks / name)
    (share / "lane_walls.py").write_text('''\
import fnmatch
import json
import tomllib
from pathlib import Path

ORCHESTRATOR = "orchestrator"
OWNED_DOC_DIRS = ("docs/reference", "docs/_public/reference", "docs/internal/reference")

def matches(rel, pat):
    return rel == pat or rel.startswith(pat + "/") or fnmatch.fnmatchcase(rel, pat)

class Walls:
    def __init__(self, lane, lanes, orchestrator_owns):
        self.lane = lane
        self.lanes = lanes
        self.orchestrator_owns = orchestrator_owns

    def orchestrator_owned(self, rel):
        return any(matches(rel.casefold(), pat.casefold()) for pat in self.orchestrator_owns)

def load_walls(*, lane, zone, owns, team_json, codeteam_home, manifest=None):
    lanes = json.loads(Path(team_json).read_text())["lanes"]
    if manifest is None:
        orchestrator_owns = ()
    else:
        with open(manifest, "rb") as f:
            orchestrator_owns = tuple(tomllib.load(f).get("orchestrator_owns", ()))
    return Walls(lane, lanes, orchestrator_owns)

def refused_by(rel, walls):
    if walls.orchestrator_owned(rel):
        return ORCHESTRATOR
    for lane, entry in walls.lanes.items():
        path = entry.get("path", "").strip("/")
        if lane != walls.lane and path not in ("", ".") and matches(rel, path):
            return lane
    return None
''')
    unused = {
        "lane_own_owns": (share, "lane_own_owns"),
        "orc_git_worktree": (hooks, "orc_git_worktree"),
        "orc_judge_from_file": (hooks, "orc_judge_from_file"),
        "orc_judge_pathspec": (hooks, "orc_judge_pathspec"),
        "zone_guard_absorb": (hooks, "absorb_refusal"),
    }
    for module, (folder, function) in unused.items():
        (folder / f"{module}.py").write_text(
            f"def {function}(*args, **kwargs):\n    raise AssertionError('unexpected {function}')\n"
        )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODETEAM_HOME", str(home / "devlop/codeteam"))
    monkeypatch.setenv("CODETEAM_SESSION", "orc")
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.delenv("CODETEAM_SWT", raising=False)
    monkeypatch.delenv("CODETEAM_ZONE", raising=False)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.syspath_prepend(str(hooks))
    for module in (*unused, "lane_walls", "orc_package_refusal", "code_package_folder", "zone_guard_own_name"):
        monkeypatch.delitem(sys.modules, module, raising=False)

    def run(path):
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(path)}, "cwd": str(repo)}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        monkeypatch.setattr(sys, "argv", [str(hooks / "zone-guard.py"), "pretool"])
        code = 0
        try:
            runpy.run_path(str(hooks / "zone-guard.py"), run_name="__main__")
        except SystemExit as exited:
            code = exited.code
        stderr = capsys.readouterr().err
        log = home / ".claude/audit/hook-events.log"
        assert not log.exists() or "error_fail_open" not in log.read_text()
        return code, stderr

    return run, repo


def test_orchestrator_owned_package_edit_is_refused(run_guard):
    run, repo = run_guard
    code, stderr = run(repo / "crates/cli/src/main.rs")
    assert code == 2
    assert "`crates/cli` is a code package folder, lane cli's (R-41)" in stderr


def test_orchestrator_owned_script_edit_is_allowed(run_guard):
    run, repo = run_guard
    code, _ = run(repo / "scripts/a.sh")
    assert code == 0


def test_unlisted_root_file_edit_is_allowed(run_guard):
    run, repo = run_guard
    code, _ = run(repo / "README")
    assert code == 0
