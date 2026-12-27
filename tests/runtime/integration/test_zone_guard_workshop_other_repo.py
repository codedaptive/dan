# codechi:test rit
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest

from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("session,target,expected", [
    pytest.param("Backporter", "other-root", 0, id="backporter-other-root"),
    pytest.param("Widget", "other-root", 0, id="lane-other-root"),
    pytest.param("Backporter", "other-file", 0, id="backporter-other-design-file"),
    pytest.param("Widget", "other-file", 0, id="lane-other-design-file"),
    pytest.param("Backporter", "other-no-docs", 0, id="backporter-other-root-no-docs"),
    pytest.param("Widget", "other-no-docs", 0, id="lane-other-root-no-docs"),
    pytest.param("Backporter", "team-file", 2, id="backporter-team-design-file"),
    pytest.param("Widget", "team-file", 2, id="lane-team-design-file"),
    pytest.param("Backporter", "unknown-root", 2, id="backporter-unknown-root"),
    pytest.param("Widget", "unknown-root", 2, id="lane-unknown-root"),
    pytest.param("Widget", "plain-root", 0, id="lane-outside-control"),
    pytest.param("Backporter", "clone-file", 2, id="backporter-nested-clone-file"),
    pytest.param("Backporter", "clone-root", 2, id="backporter-nested-clone-root"),
    pytest.param("Backporter", "nested-root", 2, id="backporter-other-root-containing-worktree"),
])
def test_pretool_workshop_other_repo(run_hook, tmp_path, session, target, expected):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    (repo / "docs/design").mkdir(parents=True)
    (repo / "docs/design/x.md").touch()
    (repo / ".git").mkdir()
    clone = repo / "docs/design/clone"
    (clone / ".git").mkdir(parents=True)
    (clone / "x.md").touch()
    scratch = team / "design/Backporter/scratchpad"
    other = scratch / "bp-base"
    (other / "docs/design").mkdir(parents=True)
    (other / "docs/design/x.md").touch()
    (other / ".git").mkdir()
    nested = scratch / "bp-nest"
    (nested / ".git").mkdir(parents=True)
    (nested / "docs/design").mkdir(parents=True)
    (nested / "docs/design/x.md").touch()
    (nested / "inner/docs/design").mkdir(parents=True)
    (nested / "inner/docs/design/x.md").touch()
    (nested / "inner/.git").write_text("gitdir: /elsewhere/.git/worktrees/inner\n")
    no_docs = scratch / "bp-git-nodocs"
    (no_docs / ".git").mkdir(parents=True)
    unknown = scratch / "bp-unknown"
    (unknown / "docs/design").mkdir(parents=True)
    (unknown / ".git").write_text("gitdir: /elsewhere/.git/worktrees/bp-base\n")
    plain = scratch / "plain"
    plain.mkdir()
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    manifest = team / "team.toml"
    manifest.write_text(
        f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
        'orchestrator_owns = ["docs"]\n'
        'workshop_files = ["docs/design/", "docs/adr/"]\n'
        '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Backporter"\nagent = "backporter"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name("CODETEAM_HOME"): str(home / "devlop/codeteam"),
                env_name("CODETEAM_MANIFEST"): str(manifest), env_name("CODETEAM_SESSION"): session})
    if session == "Widget":
        env.update({env_name("CODETEAM_ZONE"): ".", env_name("CODETEAM_SWT"): str(repo)})
    paths = {"other-root": other, "other-file": other / "docs/design/x.md", "other-no-docs": no_docs,
             "team-file": repo / "docs/design/x.md", "unknown-root": unknown, "plain-root": plain,
             "clone-file": clone / "x.md", "clone-root": clone, "nested-root": nested}
    options = "" if target.endswith("file") else "-rf "
    command = f"rm {options}{shlex.quote(str(paths[target]))}"
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=repo)
    assert result.returncode == expected, result.stderr
    if expected == 2:
        assert "designer" in result.stderr.lower()
        assert len(result.stderr.splitlines()) == 1
    else:
        assert result.stderr == ""


@pytest.mark.parametrize("session,target,expected", [
    pytest.param("Backporter", "other-root", 0, id="backporter-real-other-worktree-root"),
    pytest.param("Widget", "other-root", 0, id="lane-real-other-worktree-root"),
    pytest.param("Backporter", "team-file", 2, id="backporter-real-team-design-file"),
    pytest.param("Widget", "team-file", 2, id="lane-real-team-design-file"),
    pytest.param("Backporter", "team-worktree-file", 2, id="backporter-real-team-worktree-design-file"),
])
def test_pretool_workshop_other_repo_real_git(tmp_path, session, target, expected):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    team_worktree = team / "wo/Widget/request-one"
    other_repo = home / "devlop/other-repo"
    other_worktree = team / "design/Backporter/scratchpad/bp-base"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name("CODETEAM_HOME"): str(home / "devlop/codeteam"),
                env_name("CODETEAM_MANIFEST"): str(team / "team.toml"), env_name("CODETEAM_SESSION"): session,
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
                "PYTHONPATH": str(HOOK.parents[2] / "lib")})
    for root, worktree in ((repo, team_worktree), (other_repo, other_worktree)):
        root.mkdir(parents=True)
        worktree.parent.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(root)], env=env, check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-q", "--allow-empty", "-m", "base"],
                       env=env, check=True)
        subprocess.run(["git", "-C", str(root), "worktree", "add", "-q", "--detach", str(worktree)],
                       env=env, check=True)
    for root in (repo, team_worktree, other_worktree):
        (root / "docs/design").mkdir(parents=True)
        (root / "docs/design/x.md").touch()
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
    (team / "team.toml").write_text(
        f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
        'orchestrator_owns = ["docs"]\n'
        'workshop_files = ["docs/design/", "docs/adr/"]\n'
        '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
        '[[assistants]]\nname = "Backporter"\nagent = "backporter"\n'
    )
    if session == "Widget":
        env.update({env_name("CODETEAM_ZONE"): ".", env_name("CODETEAM_SWT"): str(repo)})
    paths = {"other-root": other_worktree, "team-file": repo / "docs/design/x.md",
             "team-worktree-file": team_worktree / "docs/design/x.md"}
    options = "-rf " if target == "other-root" else ""
    command = f"rm {options}{shlex.quote(str(paths[target]))}"
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, cwd=repo)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected, result.stderr
    if expected == 2:
        assert "designer" in result.stderr.lower()
        assert len(result.stderr.splitlines()) == 1
    else:
        assert result.stderr == ""
