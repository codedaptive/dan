"""seed_index_enabled on manifest files; a ZIT because it reads real manifest files."""
import importlib.util
import os
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]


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


def test_false_switch_disables_seed(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\nseed_index = false\n")

    assert module.seed_index_enabled(str(manifest)) is False


def test_true_switch_enables_seed(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\nseed_index = true\n")

    assert module.seed_index_enabled(str(manifest)) is True


def test_zero_switch_disables_seed(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\nseed_index = 0\n")

    assert module.seed_index_enabled(str(manifest)) is False


def test_false_string_switch_is_truthy(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nseed_index = "false"\n')

    assert module.seed_index_enabled(str(manifest)) is True


def test_missing_land_table_defaults_to_enabled(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[team]\nname = 'scratch'\n")

    assert module.seed_index_enabled(str(manifest)) is True


def test_missing_switch_defaults_to_enabled(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\nother = false\n")

    assert module.seed_index_enabled(str(manifest)) is True


def test_non_table_land_defaults_to_enabled(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text("land = true\n")

    assert module.seed_index_enabled(str(manifest)) is True


def test_missing_manifest_defaults_to_enabled(module, tmp_path):
    assert module.seed_index_enabled(str(tmp_path / "missing.toml")) is True


def test_invalid_toml_defaults_to_enabled(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land\n")

    assert module.seed_index_enabled(str(manifest)) is True


def test_non_utf8_manifest_defaults_to_enabled(module, tmp_path):
    manifest = tmp_path / "team.toml"
    manifest.write_bytes(b"\xff\xfe[land]")

    assert module.seed_index_enabled(str(manifest)) is True
