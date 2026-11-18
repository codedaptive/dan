"""preflight_lookup_cli's index check; a ZIT because it makes real .codegraph folders."""
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def module(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location(
        "preflight_lookup_cli",
        ROOT / "bin" / "land_v55" / "session" / "preflight_lookup_cli.py",
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(
        Path=Path, preflight_lookup=Mock(return_value=(0, "")), record_plan=Mock(),
        codegraph_run=sentinel.codegraph_run, seed_index=sentinel.seed_index,
        seed_index_enabled=Mock(return_value=True), os=SimpleNamespace(environ={}),
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def test_existing_database_passes_indexed_without_reading_switch(module, tmp_path):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / ".codegraph" / "codegraph.db").touch()
    files = ["one.py"]
    module.host.os.environ["CODETEAM_MANIFEST"] = "team.toml"

    module.preflight_lookup_cli(".", files)

    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), files, sentinel.codegraph_run, True, sentinel.seed_index,
    )
    module.host.seed_index_enabled.assert_not_called()


@pytest.mark.parametrize("enabled", [True, False])
def test_missing_database_uses_manifest_switch(module, tmp_path, enabled):
    files = ["one.py"]
    module.host.os.environ["CODETEAM_MANIFEST"] = "team.toml"
    module.host.seed_index_enabled.return_value = enabled

    module.preflight_lookup_cli(str(tmp_path), files)

    module.host.seed_index_enabled.assert_called_once_with("team.toml")
    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), files, sentinel.codegraph_run, False, sentinel.seed_index if enabled else None,
    )


def test_missing_database_unset_manifest_checks_none(module, tmp_path):
    module.preflight_lookup_cli(".", ["one.py"])

    module.host.seed_index_enabled.assert_called_once_with(None)
    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), ["one.py"], sentinel.codegraph_run, False, sentinel.seed_index,
    )


def test_codegraph_directory_without_database_is_missing(module, tmp_path):
    (tmp_path / ".codegraph").mkdir()
    module.host.os.environ["CODETEAM_MANIFEST"] = "team.toml"

    module.preflight_lookup_cli(".", ["one.py"])

    module.host.seed_index_enabled.assert_called_once_with("team.toml")
    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), ["one.py"], sentinel.codegraph_run, False, sentinel.seed_index,
    )
