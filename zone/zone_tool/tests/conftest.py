"""Setup shared by zone-tool's tests: the repo root, the path-loaded bin/zone-tool, patching its globals, and a
scratch git repo driven through the real CLI."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "share"), str(ROOT / "zone")]


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def zt():
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader(f"zone_tool_entry_{Path(__file__).parent.name}",
                                                      str(ROOT / "bin" / "zone-tool"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def patch_zt(zt, monkeypatch):
    """patch_zt(name, value, modules=None): set `name` on the given modules, or, with none given, on the entry and
    on every zone_tool.* module that holds it (each module binds its own copy of an imported name)."""
    def patch(name, value, modules=None):
        if modules is None:
            monkeypatch.setattr(zt, name, value, raising=False)
            modules = [module for key, module in list(sys.modules.items())
                       if key.startswith("zone_tool.") and hasattr(module, name)]
        for module in modules:
            monkeypatch.setattr(module, name, value)
    return patch


@pytest.fixture
def cli_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "pk/A").mkdir(parents=True)
    (repo / "pk/B").mkdir()
    (repo / "pk/A/test_a.py").write_text("test\n")
    (repo / "pk/A/Package.swift").write_text("// package\n")
    (repo / "pk/B/test_b.py").write_text("test\n")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CODETEAM_", "HERDR_", "GIT_", "ZONE_"))
           and k not in ("GROUP", "MAKEFLAGS", "MAKEFILES", "DIR")}
    env.update(HOME=str(tmp_path), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(tmp_path / "queue"), CODETEAM_BUILDQ="/nonexistent")

    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True, timeout=300)

    for args in (("init", "-q"), ("add", "."), ("commit", "-qm", "initial")):
        git(*args)

    def tool(*args, group=None):
        run_env = dict(env)
        if group is not None:
            run_env["GROUP"] = group
        return subprocess.run([str(ROOT / "bin/zone-tool"), *args], cwd=repo, env=run_env,
                              text=True, capture_output=True, timeout=300)

    return repo, env, tool, git
