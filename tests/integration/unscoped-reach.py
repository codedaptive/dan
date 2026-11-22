#!/opt/homebrew/bin/python3 -u
"""Unscoped file reach through the shared interface and real Git workspace history."""
import pytest


@pytest.mark.parametrize("path,base,current,expected", [
    ("docs/lanes/tools.md", "first", "tip", set()),
    ("Makefile", "first", "tip", set()),
    ("Cargo.lock", None, "tip", None),
    ("Cargo.lock", "first", "second", {"za"}),
    ("Cargo.lock", "second", "tip", None),
], ids=["document", "other-file-no-kit", "no-base", "owned-crate", "unowned-crate"])
def test_unscoped_reach(path, base, current, expected, unscoped_case):
    assert unscoped_case(path, base, current) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
