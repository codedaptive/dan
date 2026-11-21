"""The CODETEAM_RIT_SELECTOR hook and shared runtime module loaders."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import sys
import tomllib
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from picks import picks  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    selector = os.environ.get("CODETEAM_RIT_SELECTOR", "")
    if not selector:
        return
    # pytest needs the test_ prefix, so without dropping it the selector could never start a word in a function name.
    keep = [picks(selector, item.nodeid) or picks(selector, item.name.removeprefix("test_")) for item in items]
    dropped = [item for item, kept in zip(items, keep) if not kept]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = [item for item, kept in zip(items, keep) if kept]
    config.get_terminal_writer().line(
        f"CODETEAM_RIT_SELECTOR={selector}: {len(items)} selected, {len(dropped)} deselected")


@pytest.fixture(scope="module")
def runtime_codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def load_session_module(monkeypatch):
    def load(name, host):
        monkeypatch.setattr(sys, "dont_write_bytecode", True)
        spec = importlib.util.spec_from_file_location(name, ROOT / "bin" / "land_v55" / "session" / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        module.host = host
        spec.loader.exec_module(module)
        return module
    return load


@pytest.fixture
def seed_index_enabled_module(load_session_module):
    return load_session_module("seed_index_enabled", SimpleNamespace(tomllib=tomllib, Path=Path))


@pytest.fixture
def preflight_lookup_cli_module(load_session_module, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    return load_session_module("preflight_lookup_cli", SimpleNamespace(
        Path=Path, preflight_lookup=Mock(return_value=(0, "")), record_plan=Mock(),
        codegraph_run=sentinel.codegraph_run, seed_index=sentinel.seed_index,
        seed_index_enabled=Mock(return_value=True), os=SimpleNamespace(environ={}),
    ))
