import importlib.util
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "seed_index_enabled", ROOT / "bin" / "land_v55" / "session" / "seed_index_enabled.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(tomllib=tomllib, Path=Path)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def test_none_manifest_defaults_to_enabled(module):
    assert module.seed_index_enabled(None) is True


def test_empty_manifest_path_defaults_to_enabled(module):
    assert module.seed_index_enabled("") is True
