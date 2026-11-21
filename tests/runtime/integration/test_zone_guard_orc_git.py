"""Orchestrator git commands against a real manifest and package."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture
def team(tmp_path):
    home = tmp_path / "home"
    root = home / "devlop/team-product"
    repo = root / "wo/orc/request"
    (repo / "crates/cli/src").mkdir(parents=True)
    (repo / "crates/cli/Cargo.toml").touch()
    (repo / "docs").mkdir()
    (repo / ".git").mkdir()
    # A second work order tree holding the same package, for the order of the tops git acts on.
    (root / "wo/orc/other/crates/cli").mkdir(parents=True)
    (root / "wo/orc/other/crates/cli/Cargo.toml").touch()
    (root / "wo/orc/other/.git").mkdir()
    (root / "team").mkdir()
    (root / "team/team.json").write_text(json.dumps({"lanes": {"cli": {"path": "crates/cli"}}}))
    manifest = root / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_SESSION": "orc", "CODETEAM_MANIFEST": str(manifest)})
    return repo, env


def _pretool(team, tmp_path, command, subdir):
    """The hook's run on command from the row's folder: the repo (False), its docs (True), tmp_path
    ("outside") or the named folder under the repo; {repo}, {tmp} and {other} name the trees."""
    repo, env = team
    cwd = tmp_path if subdir == "outside" else repo / subdir if isinstance(subdir, str) \
        else repo / "docs" if subdir else repo
    text = command.format(repo=repo, tmp=tmp_path, other=repo.parent / "other")
    payload = {"tool_name": "Bash", "tool_input": {"command": text}, "cwd": str(cwd)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = Path(env["HOME"]) / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    return result


@pytest.mark.parametrize("command,subdir,existing,exit_code,token", [
    ("git rm crates/cli/src/main.rs", False, False, 2, None),
    ("git mv crates/cli/src/main.rs crates/cli/src/b.rs", False, False, 2, None),
    ("git rm -r .", False, False, 2, None),
    ("git rm -r :/", True, False, 2, None),
    ('git rm ":(literal)crates/cli/src/main.rs"', False, False, 2, None),
    ('git rm -r ":(glob)crates/cli/*"', False, False, 2, None),
    ('git rm -r ":(top)"', True, False, 2, None),
    ('git rm ":/crates/cli/src/main.rs"', True, False, 2, None),
    ('git rm "*" ":!crates/cli"', True, False, 0, None),
    ("git rm crates/cli/src/main.rs -- docs/x.md", False, False, 0, None),
    ('git rm -f --cached ":(top)docs/x.md"', "crates/cli", False, 0, None),
    ('git rm -- -A ":(top)docs/x.md"', "crates/cli", False, 0, None),
    ('git rm "crates/cli/$X"', False, False, 0, None),
    ('git rm "$X/main.rs"', "crates/cli", False, 0, None),
    ('git -C "$D" rm crates/cli/src/main.rs', False, False, 0, None),
    ("git commit crates/cli/src/main.rs", False, False, 0, None),
    ("git merge crates/cli", False, False, 0, None),
    ("git push origin crates/cli", False, False, 0, None),
    ("git restore crates/cli/src/main.rs", False, False, 2, None),
    ("git checkout -- crates/cli/src/main.rs", False, False, 2, None),
    ("git checkout HEAD -- crates/cli/src/main.rs", False, False, 2, None),
    ("git reset --hard HEAD~1", False, False, 2, None),
    ("git stash pop", False, False, 2, None),
    ("git stash apply", False, False, 2, None),
    ('git restore -- ":(top)crates/cli/src/main.rs"', True, False, 2, None),
    ("git checkout crates/cli/src/main.rs", False, True, 2, None),
    ('git -C "{repo}" clean -fd', "outside", False, 2, None),
    ('git -C "$D" clean -fd', False, False, 0, None),
    ('git -C "{tmp}" clean -fd', False, False, 0, None),
    ("git checkout main", False, False, 0, None),
    ("git restore docs/x.md", False, False, 0, None),
    ("git restore crates/cli/src/main.rs -- docs/x.md", False, False, 2, None),
    ("git checkout crates/cli/src/gone.rs", False, False, 2, None),
    ("git clean -fd", True, False, 2, None),
    ("git stash", False, False, 2, None),
    ("git stash -u", False, False, 2, None),
    ("git stash -m wip", False, False, 2, None),
    ("git stash push", False, False, 2, None),
    ("git stash push -k", False, False, 2, None),
    ("git stash save wip", False, False, 2, None),
    ("git stash push crates/cli/src/main.rs", False, False, 2, None),
    ("git stash push -- crates/cli/src/main.rs", False, False, 2, None),
    ("git stash -- crates/cli/src/main.rs", False, False, 2, None),
    ("git stash push -m note crates/cli/src/main.rs", False, False, 2, None),
    ("git stash -m x pop", False, False, 2, None),
    ("git stash branch tmp", False, False, 2, None),
    ("git stash store", False, False, 0, None),
    ('git stash push -- ":(top)crates/cli/src/main.rs"', True, False, 2, None),
    ("git stash push -- docs/x.md", False, False, 0, None),
    ("git stash push docs/x.md", False, False, 0, None),
    ("git stash push -m crates/cli/x docs/x.md", False, False, 0, None),
    ("git rm --pathspec-from-file=list.txt", False, False, 2, None),
    ("git rm --pathspec-from-file list.txt", False, False, 2, None),
    ("git mv --pathspec-from-file=list.txt", False, False, 2, None),
    ("git restore --pathspec-from-file=list.txt", False, False, 2, None),
    ("git restore --pathspec-from-file list.txt", False, False, 2, None),
    ("git checkout HEAD --pathspec-from-file=list.txt", False, False, 2, None),
    ("git checkout HEAD --pathspec-from-file list.txt", False, False, 2, None),
    ("git stash push --pathspec-from-file=docs/list.txt", False, False, 2, None),
    ("git stash push --pathspec-from-file list.txt", False, False, 2, None),
    ("git restore --pathspec-from-file=list.txt", True, False, 2, None),
    # The refusal names what it judged: `on` the pathspec as written, or `in` the repository top.
    ("git rm docs/x.md crates/cli/src/main.rs crates/cli/Cargo.toml", False, False, 2,
     "git rm on `crates/cli/src/main.rs`"),
    ("git mv docs/x.md crates/cli/src/main.rs crates/cli/Cargo.toml", False, False, 2,
     "git mv on `crates/cli/src/main.rs`"),
    ("git rm docs/x.md -- crates/cli/src/main.rs", False, False, 2, "git rm on `crates/cli/src/main.rs`"),
    ("git rm --pathspec-from-file=list.txt crates/cli/src/main.rs", False, False, 2, "git rm in `{repo}`"),
    ('git rm ":(top)crates/cli/src/main.rs"', True, False, 2, "git rm on `:(top)crates/cli/src/main.rs`"),
    ('git -C "$D" rm "{repo}/crates/cli/src/main.rs"', False, False, 2,
     "git rm on `{repo}/crates/cli/src/main.rs`"),
    ("git stash push docs/x.md crates/cli/src/main.rs crates/cli/Cargo.toml", False, False, 2,
     "git stash on `crates/cli/src/main.rs`"),
    ("git stash push --pathspec-from-file=list.txt docs/x.md", False, False, 2, "git stash in `{repo}`"),
    ("git stash save", False, False, 2, "git stash in `{repo}`"),
    ("git restore --pathspec-from-file=list.txt docs/x.md", False, False, 2, "git restore in `{repo}`"),
    ("git checkout --pathspec-from-file=list.txt docs/x.md", False, False, 2, "git checkout in `{repo}`"),
    ("git checkout --pathspec-from-file=list.txt docs/x.md crates/cli/src/main.rs crates/cli/Cargo.toml",
     False, False, 2, "git checkout on `crates/cli/src/main.rs`"),
    ('git -C "{tmp}" --work-tree="{repo}" clean -fd', False, False, 2, "git clean in `{repo}`"),
    ('git --work-tree="{other}" clean -fd', False, False, 2, "git clean in `{repo}`"),
    ('git -C "{other}" --work-tree="{repo}" clean -fd', False, False, 2, "git clean in `{other}`"),
])
def test_pretool_orc_git(team, tmp_path, command, subdir, existing, exit_code, token):
    repo, _ = team
    if existing:
        (repo / "crates/cli/src/main.rs").write_text("existing file\n")
    result = _pretool(team, tmp_path, command, subdir)
    assert result.returncode == exit_code
    if exit_code:
        assert "`crates/cli` is a code package folder" in result.stderr
        assert "lane cli's" in result.stderr
    else:
        assert result.stderr == ""
    if token:
        assert token.format(repo=repo, tmp=tmp_path, other=repo.parent / "other") in result.stderr
