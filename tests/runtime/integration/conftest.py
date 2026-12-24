import json
import os
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.hooks.session import Session
from dan.hooks.review_record.main import main as review_event
from dan.hooks.harness_guard.main import main as harness
from dan.hooks.zone_guard.main import main as zone
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES, tree_inputs


def _run_hook(script, args=(), *, input, env, extra=None, cwd=None, configure=None):
    home = Path(env["HOME"])
    root = home.parent if script.name == "harness-guard.py" and home.name == "home" else home
    ctx = Session(**tree_inputs(root, env, input, cwd=str(cwd or home)))
    if extra:
        ctx.ports.git.config_files.update(tree_inputs(extra)["ports"].git.config_files)
    if configure:
        configure(ctx)
    try:
        if script.name == "zone-guard.py":
            status = zone(ctx, args[0])
        elif script.name == "harness-guard.py":
            status = harness(ctx)
        elif script.name == "review-record.py":
            status = review_event(ctx)
        else:
            raise ValueError(script)
    except SystemExit as stop:
        status = stop.code
    files = ctx.ports.files
    if files.exists(ctx.LOG):
        assert "error_fail_open" not in files.read_text(ctx.LOG)
    return SimpleNamespace(returncode=status or 0, stdout=ctx.stdout.getvalue(),
                           stderr=ctx.stderr.getvalue(), ctx=ctx, files=files)


def _team_env(tmp_path, session, team="team-product", jin=True):
    home = tmp_path / "home"
    root = home / "devlop" / team
    repo = root / "workcrews/cli/repo-cli"
    (repo / "crates/cli").mkdir(parents=True)
    (repo / "crates/cli/package.json").write_text("{}")
    (repo / ".git").mkdir()
    (root / "team").mkdir()
    (root / "team/team.json").write_text(json.dumps({"lanes": {"cli": {"path": "crates/cli"}}}))
    manifest = root / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n"
                        "[land]\n" + ("jin = 2\n" if jin else "") +
                        f"root_files = {json.dumps(['jin.toml'] if jin else [])}\n")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest)})
    if session != "none":
        env[env_name('CODETEAM_SESSION')] = "cli" if session == "lane" else "Kong-X"
    if session == "lane":
        env.update({env_name('CODETEAM_ZONE'): "crates/cli", env_name('CODETEAM_SWT'): str(repo)})
    return repo, env


def _without_home(text, home):
    def relative_or_absolute(match):
        root = os.path.normpath(match[1])
        path = os.path.normpath(match[0])
        return path.removeprefix(root) if Path(path).is_relative_to(root) else path

    roots = sorted({str(home), os.path.realpath(home)}, key=len, reverse=True)
    return re.sub(r'(' + '|'.join(map(re.escape, roots)) + r')(?:/[^"\'\s]*)?(?=["\'\s]|$)',
                  relative_or_absolute, text)


def _docs_team(tmp_path, session, kind, docs, workshop):
    home = tmp_path.resolve() / "home"
    team = home / "devlop/team-example"
    repo = home / "devlop/main-repo"
    folder = team / ("zwt/Widget" if kind == "zone" else "wo/Widget/request-one")
    sandbox = team / "sandbox/s1/repo"
    repo.mkdir(parents=True)
    folder.parent.mkdir(parents=True)
    sandbox.mkdir(parents=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.pop("UNSET_X", None)
    env.update(HOME=str(home), **{env_name('CODETEAM_HOME'): str(home / "devlop/codeteam")},
               **{env_name('CODETEAM_MANIFEST'): str(team / "team.toml")}, **{env_name('CODETEAM_SESSION'): session},
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@e.invalid",
                    "commit", "-q", "--allow-empty", "-m", "base"], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(folder)], env=env, check=True)
    subprocess.run(["git", "init", "-q", str(sandbox)], env=env, check=True)
    (home / "outside").mkdir()
    for name, target in (("fix.diff", "README.md"), ("spec.diff", "zone/docs/SPEC.md"),
                         ("interface.diff", "zone/docs/INTERFACE.md")):
        (home / "outside" / name).write_text(f"--- a/{target}\n+++ b/{target}\n@@ -1 +1 @@\n-base\n+new\n")
    if session == "Widget":
        env.update(**{env_name('CODETEAM_ZONE'): "."}, **{env_name('CODETEAM_SWT'): str(team / "workcrews/Widget/swt")})
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}, "Other": {"path": "other"}}}))
    manifest = (f"worktree_root = {json.dumps(str(team))}\nrepo = {json.dumps(str(repo))}\n"
                + ('workshop_files = ["docs/design/"]\n' if workshop else "")
                + '[[lanes]]\nname = "Widget"\npath = "."\n[[lanes]]\nname = "Other"\npath = "other"\n'
                + '[[assistants]]\nname = "Designer-Dan"\nrole = "designer"\nagent = "repo-designer"\n'
                + '[[assistants]]\nname = "Kong"\nagent = "spec-guard"\n')
    if docs in ("Docs", "Scribe", "uppercase"):
        name = "Docs" if docs == "uppercase" else docs
        agent = "DOCS" if docs == "uppercase" else "docs"
        manifest += f'[[assistants]]\nname = "{name}"\nagent = "{agent}"\n'
    elif docs == "role-only":
        manifest += '[seats]\ndocs = "Docs"\n[[assistants]]\nname = "Docs"\nrole = "docs"\nagent = "spec-guard"\n'
    (team / "team.toml").write_text(manifest)

    for name in ("docs/reference/SPEC.md", "zone/docs/INTERFACE.md", "zone/docs/SPEC.md", "README.md", "docs/design/SPEC-x.md",
                 "SPEC.md", "zone/docs/x.py"):
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("base\n")
    base = "a" * 40
    git_dir = Path((folder / ".git").read_text().strip().removeprefix("gitdir: "))
    (git_dir / "wuji-folder.json").write_text(json.dumps({"kind": "zone" if kind == "zone" else "request", "zone": "Widget", "base": base}))
    return home, team, repo, folder, sandbox, env


@pytest.fixture
def run_hook() -> Callable:
    return _run_hook


@pytest.fixture
def team_env() -> Callable:
    return _team_env


@pytest.fixture
def without_home() -> Callable:
    return _without_home


@pytest.fixture
def docs_team() -> Callable:
    return _docs_team
