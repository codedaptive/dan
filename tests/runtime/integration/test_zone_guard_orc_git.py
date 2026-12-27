# codechi:test rit
"""Orchestrator git commands against a real manifest and package."""
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path

import pytest

from dan.model.errors import GitError


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The team tree, built once for the module; team puts back what a case changes."""
    tmp = tmp_path_factory.mktemp("orc-git")
    home = tmp / "home"
    root = home / "devlop/team-product"
    repo = root / "wo/orc/request"
    (repo / "crates/cli/src").mkdir(parents=True)
    (repo / "crates/cli/~/x").mkdir(parents=True)
    (home / "x").mkdir()
    (repo / "crates/cli/Cargo.toml").touch()
    (repo / "docs").mkdir()
    (repo / ".git").mkdir()
    # A second work order tree holding the same package, for the order of the tops git acts on.
    (root / "wo/orc/other/crates/cli").mkdir(parents=True)
    (root / "wo/orc/other/crates/cli/Cargo.toml").touch()
    (root / "wo/orc/other/.git").mkdir()
    (root / "team").mkdir()
    (root / "team/team.json").write_text(json.dumps({"lanes": {"cli": {"path": "crates/cli"}}}))
    whole = home / "devlop/team-whole"
    (whole / "workcrews/whole/swt/.git").mkdir(parents=True)
    (whole / "team").mkdir()
    (whole / "team/team.json").write_text(json.dumps({"lanes": {"whole": {"path": "."}}}))
    (whole / "team.toml").write_text('orchestrator_owns = ["private"]\n')
    manifest = root / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_SESSION'): "orc", env_name('CODETEAM_MANIFEST'): str(manifest)})
    return tmp, repo, env


@pytest.fixture
def team(built):
    """The repo, a copy of its env, and the folder the tree is built in ({tmp}, the "outside" folder)."""
    # The hook writes only its audit log, and an `existing` row writes crates/cli/src/main.rs: remove both.
    tmp, repo, env = built
    (Path(env["HOME"]) / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    (repo / "crates/cli/src/main.rs").unlink(missing_ok=True)
    return repo, dict(env), tmp


def _pretool(run_hook, team, command, subdir, configure=None):
    """The hook's run on command from the row's folder: the repo (False), its docs (True), the tree's folder
    ("outside") or the named folder under the repo; {repo}, {tmp} and {other} name the trees."""
    repo, env, tmp = team
    cwd = tmp if subdir == "outside" else repo / subdir if isinstance(subdir, str) \
        else repo / "docs" if subdir else repo
    if subdir == "whole-lane":
        whole = Path(env["HOME"]) / "devlop/team-whole"
        cwd = whole / "workcrews/whole/swt"
        env.update({env_name('CODETEAM_SESSION'): "whole", env_name('CODETEAM_ZONE'): ".",
                    env_name('CODETEAM_SWT'): str(cwd), env_name('CODETEAM_MANIFEST'): str(whole / "team.toml")})
    text = command.format(repo=repo, tmp=tmp, other=repo.parent / "other")
    payload = {"tool_name": "Bash", "tool_input": {"command": text}, "cwd": str(cwd)}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env, configure=configure)
    log = Path(env["HOME"]) / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    return result


@pytest.mark.parametrize("command,subdir,existing,exit_code,token", [
    pytest.param('git -C "~/x" rm f', "crates/cli", False, 2, None, id="orc-git-c-quoted-tilde-package"),
    pytest.param("git add .", "whole-lane", False, 0, None, id="orc-only-git-add-own-root-allowed"),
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
    ("frob git reset --hard HEAD~1", False, False, 2, "git reset"),
    ("frob git clean -fd", True, False, 2, "git clean"),
    ("frob git checkout -- crates/cli/src/main.rs", False, False, 2, "crates/cli/src/main.rs"),
    ("frob git checkout main", False, False, 0, None),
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
def test_pretool_orc_git(run_hook, team, command, subdir, existing, exit_code, token):
    repo, _, tmp = team
    if existing:
        (repo / "crates/cli/src/main.rs").write_text("existing file\n")
    result = _pretool(run_hook, team, command, subdir)
    assert result.returncode == exit_code
    if exit_code:
        assert "`crates/cli` is a code package folder" in result.stderr
        assert "lane cli's" in result.stderr
    else:
        assert result.stderr == ""
    if token:
        assert token.format(repo=repo, tmp=tmp, other=repo.parent / "other") in result.stderr


@pytest.mark.parametrize("command,state,exit_code,token", [
    pytest.param("git rm -r .", "clean", 2, "git rm on `.`", id="whole-rm-root-holds-private"),
    pytest.param("git rm -r :/", "clean", 2, "git rm on `:/`", id="whole-rm-top-holds-private"),
    pytest.param("git mv . ../moved", "clean", 2, "git mv on `.`", id="whole-mv-root-holds-private"),
    pytest.param("git add .", "untracked", 2, "git add on `.`", id="whole-add-root-untracked-private"),
    pytest.param("git add .", "deleted", 2, "git add on `.`", id="whole-add-root-deleted-private"),
    pytest.param("git rm -r .", "deleted", 2, "git rm on `.`", id="whole-rm-root-deleted-private"),
    pytest.param("git add :/", "untracked", 2, "git add on `:/`", id="whole-add-top-untracked-private"),
    pytest.param("git add .", "clean", 0, None, id="whole-add-root-clean-private"),
    pytest.param("git add *", "untracked", 2, "git add on `*`", id="whole-add-glob-holds-private"),
    pytest.param("git rm -r *", "clean", 2, "git rm on `*`", id="whole-rm-glob-holds-private"),
    pytest.param("git add src/*", "untracked", 0, None, id="whole-add-unrelated-glob"),
    pytest.param("git add .", "git-fails", 2, "git add on `.`", id="whole-add-git-fails"),
    pytest.param("git rm -r .", "git-fails", 2, "git rm on `.`", id="whole-rm-git-fails"),
    pytest.param("git mv . ../moved", "git-fails", 2, "git mv on `.`", id="whole-mv-git-fails"),
    pytest.param("git add src/x", "untracked", 0, None, id="whole-add-unrelated-path"),
    pytest.param("git mv src/x .", "untracked", 0, None, id="whole-mv-destination-holds-private"),
    pytest.param("git add -A", "untracked", 2, "git add on `:/`", id="whole-add-all-untracked"),
    pytest.param("git add -u", "deleted", 2, "git add on `:/`", id="whole-add-update-deleted"),
    pytest.param("git add --all", "untracked", 2, "git add on `:/`", id="whole-add-long-all-untracked"),
    pytest.param("git add --update", "deleted", 2, "git add on `:/`", id="whole-add-long-update-deleted"),
    pytest.param("git add -fA", "untracked", 2, "git add on `:/`", id="whole-add-cluster-all-untracked"),
    pytest.param("git add -uv", "deleted", 2, "git add on `:/`", id="whole-add-cluster-update-deleted"),
    pytest.param("git add -A", "clean", 0, None, id="whole-add-all-clean"),
    pytest.param("git add -A src/x", "untracked", 0, None, id="whole-add-all-explicit-path"),
    pytest.param("cd src && git add -A", "untracked", 2, "git add on `:/`", id="whole-add-all-subfolder"),
    pytest.param('git add "$X"', "clean", 2, "git add on `$X`", id="whole-add-dollar"),
    pytest.param("git add ':(top)$X'", "clean", 2, "git add on `:(top)$X`", id="whole-add-top-dollar"),
    pytest.param('git rm "src/$X"', "clean", 2, "git rm on `src/$X`", id="whole-rm-dollar"),
    pytest.param('git mv "src/$X" src/y', "clean", 2, "git mv on `src/$X`", id="whole-mv-dollar"),
    pytest.param("git add -A ':!src'", "untracked", 2, "git add on `:/`", id="whole-add-all-exclude-src"),
    pytest.param("git add -A ':!private'", "untracked", 0, None, id="whole-add-all-exclude-private"),
    pytest.param("git add -A ':!private/other'", "untracked", 2, "git add on `:/`",
                 id="whole-add-all-exclude-private-other"),
    pytest.param("git add ':!src'", "untracked", 2, "git add on `:/`", id="whole-add-exclude-src"),
    pytest.param("cd src && git add -A ':(exclude)x'", "untracked", 2, "git add on `:/`",
                 id="whole-add-all-exclude-subfolder"),
    pytest.param("git add -A ':^src'", "untracked", 2, "git add on `:/`", id="whole-add-all-exclude-caret-src"),
    pytest.param("git rm -r ':!src'", "clean", 2, "git rm on `:/`", id="whole-rm-exclude-src"),
    pytest.param("git rm -r ':!private'", "clean", 2, "git rm on `:/`", id="whole-rm-exclude-private"),
    pytest.param("git add --pathspec-from-file=list", "clean", 2, "git add on `--pathspec-from-file=list`",
                 id="whole-add-pathspec-file-equals"),
    pytest.param("git add --pathspec-from-file list", "clean", 2, "git add on `--pathspec-from-file`",
                 id="whole-add-pathspec-file-space"),
    pytest.param("git add --pathspec-from=list", "clean", 2, "git add on `--pathspec-from=list`",
                 id="whole-add-pathspec-from-equals"),
    pytest.param("git add --pathspec-fr list", "clean", 2, "git add on `--pathspec-fr`",
                 id="whole-add-pathspec-fr-space"),
    pytest.param("git add --pathspec-file-nul --pathspec-from-file=list", "clean", 2,
                 "git add on `--pathspec-file-nul`", id="whole-add-pathspec-file-nul"),
    pytest.param('git add --pathspec-from-file="$F"', "clean", 2, "cannot read which paths the file names",
                 id="whole-add-pathspec-file-dollar"),
    pytest.param("git rm --pathspec-from-file=list", "clean", 2, "git rm on `--pathspec-from-file=list`",
                 id="whole-rm-pathspec-file-equals"),
    pytest.param("git rm --cached --pathspec-fr list", "clean", 2, "git rm on `--pathspec-fr`",
                 id="whole-rm-pathspec-fr-space"),
    pytest.param("git add -- --pathspec-from-file=list", "clean", 0, None, id="whole-add-pathspec-after-dashdash"),
])
def test_pretool_whole_lane_holding_orchestrator_path(run_hook, team, command, state, exit_code, token):
    _, env, _ = team
    root = Path(env["HOME"]) / "devlop/team-whole/workcrews/whole/swt"
    private = root / "private"
    src = root / "src"
    private.mkdir()
    src.mkdir()
    try:
        (private / "file").write_text("private\n")
        (src / "x").write_text("source\n")

        def configure(ctx):
            git = ctx.ports.git
            git.stage(str(root))
            git.commit(str(root), "fixture")
            if state == "untracked":
                git.remove_files(str(root), ("private/file",), index_only=True)
                git.commit(str(root), "untrack fixture")
            elif state in ("deleted", "git-fails"):
                (private / "file").unlink()
                private.rmdir()
                ctx.ports.files.remove_tree(private)
                del git.working(str(root)).files["private/file"]
                if state == "git-fails":
                    class FailingGuardedGit:
                        def __getattr__(self, name):
                            return getattr(git, name)

                        def status(self, *args, **kwargs):
                            raise GitError("git unavailable")

                        files = status

                    ctx.ports.guarded = FailingGuardedGit()

        result = _pretool(run_hook, team, command, "whole-lane", configure=configure)
        assert result.returncode == exit_code, result.stderr
        if token:
            assert token in result.stderr
            if "--pathspec-" in command:
                assert "cannot read which paths the file names" in result.stderr
            elif "$" in token:
                assert "no $" in result.stderr
            else:
                assert "orchestrator" in result.stderr
                assert "orchestrator_owns" in result.stderr
        else:
            assert result.stderr == ""
    finally:
        (private / "file").unlink(missing_ok=True)
        (src / "x").unlink(missing_ok=True)
        if private.exists():
            private.rmdir()
        src.rmdir()


@pytest.fixture(scope="module")
def owner_team(tmp_path_factory):
    home = tmp_path_factory.mktemp("owner") / "home"
    root = home / "devlop/team-x"
    repo = root / "workcrews/land/swt"
    (root / "team").mkdir(parents=True)
    (root / "team/team.json").write_text(json.dumps({"lanes": {
        "land": {"path": ".", "owns": ["tests/integration/test_land_*.py", "lib/land",
                                        "tests/unit/test_land_*.py"]},
        "hooks": {"path": ".", "owns": ["lib/hooks", "tests/unit"]},
    }}))
    manifest = root / "team.toml"
    manifest.write_text('orchestrator_owns = ["tests/integration"]\n')
    (repo / ".git").mkdir(parents=True)
    for path in ("tests/unit/test_land_x.py", "lib/land/x.py"):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("x\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SWT'): str(repo), env_name('CODETEAM_ZONE'): "."})
    return repo, env


@pytest.mark.parametrize("lane,tool,value,expected", [
    pytest.param("land", "Bash", "git mv tests/unit/test_land_x.py tests/integration/test_land_x.py",
                 "is owned by the orchestrator (the team manifest's orchestrator_owns names it)",
                 id="land-git-mv-orchestrator"),
    pytest.param("land", "Edit", "tests/integration/test_land_x.py",
                 ("is owned by the orchestrator (the team manifest's orchestrator_owns names it)",
                  ": its entry `tests/integration` wins over the land lane's owns entry "
                  "`tests/integration/test_land_*.py`, since orchestrator_owns comes before a lane's owns"),
                 id="land-edit-orchestrator"),
    pytest.param("hooks", "Bash", "git add lib/land/x.py", "is in the land lane's folder",
                 id="hooks-git-add-land"),
    pytest.param("hooks", "Bash", 'git rm "lib/land/$X"',
                 ("git rm on `lib/land/$X`", "is in the land lane's folder"), id="hooks-git-rm-land-dollar"),
    pytest.param("hooks", "Edit", "lib/land/x.py", "is in the land lane's folder", id="hooks-edit-land"),
    pytest.param("hooks", "Edit", "{root}/zwt/land/lib/land/x.py", "is in the land lane's folder",
                 id="hooks-edit-land-worktree"),
    pytest.param("hooks", "Edit", "{root}/zwt/land/tests/unit/test_land_x.py",
                 "is in the land lane's folder: its entry `tests/unit/test_land_*.py` wins over the hooks lane's owns entry `tests/unit`",
                 id="hooks-edit-land-longer-entry-worktree"),
    pytest.param("hooks", "Edit", "{root}/workcrews/land/repo-land/lib/land/x.py", "the land lane's folder",
                 id="hooks-edit-land-standing-worktree"),
    pytest.param("hooks", "Edit", "{root}/zwt/land/tests/integration/test_land_x.py",
                 "is owned by the orchestrator (the team manifest's orchestrator_owns names it)",
                 id="hooks-edit-orchestrator-in-land-worktree"),
    pytest.param("hooks", "Edit", "tests/unit/test_land_x.py",
                 ("is in the land lane's folder",
                  ": its entry `tests/unit/test_land_*.py` wins over the hooks lane's owns entry `tests/unit`"),
                 id="hooks-edit-land-longer-entry"),
])
def test_pretool_walled_refusal_names_owner(run_hook, owner_team, lane, tool, value, expected):
    repo, base_env = owner_team
    env = dict(base_env, **{env_name('CODETEAM_SESSION'): lane})
    value = value.format(root=repo.parents[2])
    tool_input = {"command": value} if tool == "Bash" else {"file_path": str(repo / value)}
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(repo)}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env)
    assert result.returncode == 2, result.stderr
    for token in (expected,) if isinstance(expected, str) else expected:
        assert token in result.stderr, result.stderr
    assert f"({lane} lane)" not in result.stderr


@pytest.mark.parametrize("command", [
    pytest.param("git add --pathspec-from-file=list", id="hooks-add-pathspec-file-equals"),
    pytest.param("git rm --pathspec-from-file list", id="hooks-rm-pathspec-file-space"),
    pytest.param("git add -A ':!lib/land'", id="hooks-add-all-exclude-land"),
])
def test_pretool_walled_git_pathspec_unchanged(run_hook, owner_team, command):
    repo, base_env = owner_team
    env = dict(base_env, **{env_name('CODETEAM_SESSION'): "hooks"})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = run_hook(HOOK, ["pretool"], input=json.dumps(payload), env=env)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
