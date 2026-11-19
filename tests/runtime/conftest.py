"""The CODETEAM_RIT_SELECTOR hook (collect only the tests it picks, picks.py's rule) and the fixtures that
load a bin/land_v55/session module with a fake host."""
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
