import pytest


@pytest.fixture
def module(seed_index_enabled_module):
    return seed_index_enabled_module


def test_none_manifest_defaults_to_enabled(module):
    assert module.seed_index_enabled(None) is True


def test_empty_manifest_path_defaults_to_enabled(module):
    assert module.seed_index_enabled("") is True
