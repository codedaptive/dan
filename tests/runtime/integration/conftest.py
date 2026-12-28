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
from dan.model.errors import GitError
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES, tree_inputs
from seat_role_team import seat_role_team
from zone_guard_ref_fixtures import one_ref_rule


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


class FailingGuardedGit:
    def __init__(self, git):
        self.git = git

    def __getattr__(self, name):
        return getattr(self.git, name)

    def status(self, *args, **kwargs):
        raise GitError("git unavailable")

    files = status


@pytest.fixture
def failing_guarded_git():
    return FailingGuardedGit


@pytest.fixture(scope="module")
def whole_lane_team(tmp_path_factory):
    home = tmp_path_factory.mktemp("whole-lane") / "home"
    whole = home / "devlop/team-whole"
    root = whole / "workcrews/whole/swt"
    (root / ".git").mkdir(parents=True)
    (whole / "team").mkdir()
    (whole / "team/team.json").write_text(json.dumps({"lanes": {"whole": {"path": "."}}}))
    (whole / "team.toml").write_text('orchestrator_owns = ["private", "secret"]\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_SESSION'): "whole", env_name('CODETEAM_ZONE'): ".",
                env_name('CODETEAM_SWT'): str(root), env_name('CODETEAM_MANIFEST'): str(whole / "team.toml")})
    return root, env


@pytest.fixture(params=[0, 2], ids=["jin-0", "jin-2"])
def jin(request):
    return request.param


@pytest.fixture(params=["send-back", "fix-forward", "scripted"])
def review_mode(request):
    return request.param


@pytest.fixture
def rendered_role(runtime_session, seat_role_team, template, jin, review_mode):
    seat_role_team.mirror_remote = "none"
    seat_role_team.m["land"]["jin"] = jin
    if review_mode == "fix-forward":
        seat_role_team.m["review"] = review_mode
    elif review_mode == "scripted":
        seat_role_team.m["land"]["approval"] = review_mode
    source = (Path(__file__).resolve().parents[3] / "roles" / template).read_text()
    values = runtime_session.common_values(seat_role_team)
    values.update(runtime_session.ccjin_values(seat_role_team, {"path": "lib/app"}, values["ccjin"]))
    seat_keys = (
        "name", "job", "cwd", "channel", "assistant_link_rows", "branch", "lane_rows", "assistant_rows",
        "link_rows", "promotion", "start_lanes", "lane", "lane_path", "coord", "walls", "guide", "ledger",
        "lane_channel", "worktree", "workdir_note", "coder", "lane_branch", "unit_wt", "branch_rows", "sleep_cmd",
    )
    values.update({name: "fixture" for name in seat_keys if name not in values})
    return runtime_session.render(source, values)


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
    def run(*args, **kwargs):
        run.result = _run_hook(*args, **kwargs)
        return run.result
    return run


@pytest.fixture
def team_env() -> Callable:
    return _team_env


@pytest.fixture
def without_home() -> Callable:
    return _without_home


@pytest.fixture
def docs_team() -> Callable:
    return _docs_team


@pytest.fixture(scope="module")
def ref_moves_tree(tmp_path_factory):
    """The request tree and its git repo, built once for the module; the sessions differ only in env."""
    home = tmp_path_factory.mktemp("ref-moves") / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    (team / "team.toml").write_text("")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_MANIFEST'): str(team / "team.toml")})
    (team / "zwt/other").mkdir(parents=True)
    (request / "packages").mkdir()
    (request / "packages/fixture").write_text("fixture\n")
    (request / ".git").mkdir()
    return SimpleNamespace(home=home, team=team, request=request, env=env)


@pytest.fixture
def check_pretool(run_hook, ref_moves_tree, tmp_path):
    log = ref_moves_tree.home / ".claude/audit/hook-events.log"
    log.unlink(missing_ok=True)

    def check(session, command, refused, token, git, global_config=None):
        env = dict(ref_moves_tree.env, **{env_name('CODETEAM_SESSION'): session})
        if global_config:
            env["GIT_CONFIG_GLOBAL"] = str(global_config)
        if session in ("lane", "foreign"):
            env.update({env_name('CODETEAM_SWT'): str(ref_moves_tree.team / "workcrews/zone/swt"),
                        env_name('CODETEAM_SESSION'): "zone", env_name('CODETEAM_ZONE'): "zone", env_name('CODETEAM_OWNS'): "zone",
                        env_name('CODETEAM_HOME'): str(ref_moves_tree.home / "devlop/codeteam")})
        cwd = ref_moves_tree.team / "zwt/other" if session == "foreign" else ref_moves_tree.request
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
        result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, extra=tmp_path)
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert result.stderr.startswith("Zone guard:")
            parts = token if isinstance(token, tuple) else (token,)
            for part in parts:
                assert part in result.stderr
            one_ref_rule(result.stderr, parts)
            if git:
                assert "outside zone" not in result.stderr
        else:
            assert result.stderr == ""
    return check
