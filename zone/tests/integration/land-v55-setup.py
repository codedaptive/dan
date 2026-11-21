"""The setup the land tests in this folder share: load_entry, the one way they load bin/codeteam-land (or another
file) as a fresh module; environment and isolated_env, a child's environment with HOME and the build queue in a test
folder; COMMITTER, git's author and committer for a HOME with no .gitconfig; and git, a git command in a repository.

A test file gets it with `setup = importlib.import_module("land-v55-setup")`: this folder is first on sys.path both
when the file runs as `python3 FILE` and under pytest's prepend import mode. The runners also run this file as a
script, so importing it only defines names. It holds no state, since sys.modules keeps one copy for every file of a
run.

tests/unit/land-v55-setup.py holds the same load_entry: tests/unit's land-v54.py, land-v55-refused-publish.py and
land-v55-zit-passes.py, which tests here run, import this module under that name. Keep the two the same.
"""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import patch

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
