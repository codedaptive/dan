"""Tests for generated_key (the `[land] generated` table)."""
import pytest

from codeteam_generated_key import generated_key


KEY_ROWS = {
    "mapping-with-generated": (
        {"land": {"generated": {"g/*.json": ["in/a", "in/b"]}}},
        {"g/*.json": ("in/a", "in/b")},
    ),
    "mapping-without-generated": ({}, {}),
}


@pytest.mark.parametrize("manifest, expected", KEY_ROWS.values(), ids=KEY_ROWS)
def test_generated_key(manifest, expected):
    assert generated_key(manifest) == expected
