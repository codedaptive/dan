"""The setup the land tests in this folder share: load_entry, the one way they load bin/codeteam-land (or another
file) as a fresh module.

A test file gets it with `setup = importlib.import_module("land-v55-setup")`: this folder is first on sys.path both
when the file runs as `python3 FILE` and under pytest's prepend import mode. The runners also run this file as a
script, so importing it only defines names. It holds no state, since sys.modules keeps one copy for every file of a
run.

zone/tests/integration/land-v55-setup.py holds the same load_entry: the integration tests run land-v54.py,
land-v55-refused-publish.py and land-v55-zit-passes.py from this folder, and those then import that folder's module
under this name. Keep the two the same.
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

LAND = Path(__file__).resolve().parents[2] / "bin" / "codeteam-land"
# What subprocess.run returns by default while a module executes, so loading it runs no real command.
QUIET = MappingProxyType({"stdout": "", "returncode": 0})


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
