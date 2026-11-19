"""seed_index_enabled on manifest files; a ZIT because it reads real manifest files."""
import os

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only (D281); run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def module(seed_index_enabled_module):
    return seed_index_enabled_module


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
