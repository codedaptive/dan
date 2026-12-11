import pytest


@pytest.fixture
def module(seed_index_enabled_module):
    return seed_index_enabled_module


@pytest.mark.parametrize("manifest", [None, ""], ids=["none", "empty"])
def test_manifest_defaults_to_enabled(module, manifest):
    assert module.seed_index_enabled(manifest) is True
