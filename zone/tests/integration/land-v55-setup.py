"""The setup the land tests in this folder share: load_entry, the one way they load bin/codeteam-land (or another
file) as a fresh module; environment and isolated_env, a child's environment with HOME and the build queue in a test
folder; COMMITTER, git's author and committer for a HOME with no .gitconfig; git and git_out, a git command in a
repository; land_module, bin/codeteam-land loaded for one pytest test; team, the Mock team of the landing-set tests;
and promote_repo, the promotion-intent repo and team.

A test file gets it with `setup = importlib.import_module("land-v55-setup")`: this folder is first on sys.path both as
`python3 FILE` and under pytest's prepend import mode. The runners also run this file as a script, so importing it
only defines names. It holds no state, since sys.modules keeps one copy for every file of a run.

tests/unit/land-v55-setup.py holds the same load_entry and team. Keep both load_entry copies the same: tests/unit's
land-v54.py, land-v55-refused-publish.py, land-v55-send-back.py and land-v55-zit-passes.py, which tests here run,
import this module under that name.
"""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock, patch

LAND = Path(__file__).resolve().parents[3] / "bin" / "codeteam-land"
# What subprocess.run returns by default while a module executes, so loading it runs no real command.
QUIET = MappingProxyType({"stdout": "", "returncode": 0})
COMMITTER = MappingProxyType({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                              "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def load_entry(name, path=LAND, *, run=QUIET, env=None, clear=False, register=False):
    """A new module named name, executed from path (default bin/codeteam-land); each call executes it again, so a test
    may set names on it. While it executes, subprocess.run returns SimpleNamespace(**run), raises run when it is an
    exception, or is the real one when run is None; env patches os.environ (emptied first when clear); register puts
    the module in sys.modules under name before it executes."""
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    if register:
        sys.modules[name] = module
    with ExitStack() as stack:
        if env is not None:
            stack.enter_context(patch.dict(os.environ, env, clear=clear))
        if isinstance(run, BaseException):
            stack.enter_context(patch.object(subprocess, "run", side_effect=run))
        elif run is not None:
            stack.enter_context(patch.object(subprocess, "run", return_value=SimpleNamespace(**run)))
        loader.exec_module(module)
    return module


def environment(home: Path, **extra: str) -> dict[str, str]:
    """os.environ without CODETEAM_, HERDR_ and GIT_ names, with HOME at home, no system or global git config, the
    build queue beside home, and extra."""
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"), **extra)
    return env


def isolated_env(home):
    """environment(home) with no extra, and without GROUP as well."""
    env = {key: value for key, value in os.environ.items()
           if key != "GROUP" and not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               CODETEAM_QUEUE_DIR=str(home.parent / "build-queue"))
    return env


def git(repo: Path, *args: str, check: bool = True, env=None) -> subprocess.CompletedProcess:
    """git args in repo, its output captured as text; check raises on a failure; env None inherits os.environ."""
    return subprocess.run(["git", *args], cwd=repo, check=check, env=env, capture_output=True, text=True)


def land_module(monkeypatch, tmp_path, name):
    """A new bin/codeteam-land module named name for one test, through monkeypatch: GIT_, JJ_, CODETEAM_ and HERDR_
    names gone from os.environ, the ssh socket and build queue in tmp_path, no global or system git config, no git
    prompt, and the module in sys.modules until the test ends."""
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    loader = importlib.machinery.SourceFileLoader(name, str(LAND))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    monkeypatch.setitem(sys.modules, name, module)
    loader.exec_module(module)
    return module


def team(cfg=None, env=None):
    """A Mock team: zones A and B, cfg answering c(), env as manifest env, new queue, reviews and wo folders."""
    obj = Mock()
    obj.cfg = cfg or {}
    obj.m = {"env": env or {}}
    obj.c.side_effect = lambda key, default: obj.cfg.get(key, default)
    obj.zones = {"A": ["a", "shared"], "B": ["b", "shared"]}
    obj.root = Path("/team")
    obj.repo = Path("/repo")
    obj.integration = "integration"
    obj.landing = "landing"
    obj.lab = False
    obj.manifest = Path("/team.toml")
    obj.dir = Path(tempfile.mkdtemp(prefix="land-set-unit-"))
    for name in ("queue", "reviews", "wo"):
        (obj.dir / name).mkdir()
    return obj


def git_out(repo, *args):
    """git args in repo as author t <t@t>, raising on a failure; its output, stripped."""
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


def promote_repo(cl, root, divergent, fresh=False):
    """A repo and cl.Team under root at a promotion of landing C to H: (team, promote.json path, C, old, H)."""
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n[land]\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    git_out(repo, "init", "-q", "-b", "main")
    git_out(repo, "commit", "-q", "--allow-empty", "-m", "base0")
    git_out(repo, "branch", "integration")
    if divergent:
        git_out(repo, "checkout", "-q", "integration")
        git_out(repo, "commit", "-q", "--allow-empty", "-m", "Bob commit")
        git_out(repo, "checkout", "-q", "main")
    old = git_out(repo, "rev-parse", "integration")
    if fresh:
        base = git_out(repo, "rev-parse", "main")
        C = git_out(repo, "commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "landing C")
        git_out(repo, "branch", "landing", C)
        (team.dir / "validation-results.jsonl").write_text(json.dumps({"commit": C, "result": "pass", "tests": []}) + "\n")
    else:
        git_out(repo, "commit", "-q", "--allow-empty", "-m", "landing C")
        C = git_out(repo, "rev-parse", "main")
    H = git_out(repo, "commit-tree", f"{C}^{{tree}}", "-p", C, "-m", "landing H")
    path = team.dir / "promote.json"
    if not fresh:
        path.write_text(json.dumps({"C": C, "old_integration": old, "time": "t"}))
    return team, path, C, old, H
