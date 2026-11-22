#!/opt/homebrew/bin/python3 -u
"""The shared reach interface selects scripts from a real tracked workspace."""
import pytest


@pytest.mark.parametrize("changed,expected", [
    ("lib/leaf.dat", ["tests/integration/a.py", "tests/integration/unnamed.py"]),
    ("lib/other.py", ["tests/integration/b.sh", "tests/integration/unnamed.py"]),
    ("tests/integration/conftest.py", None),
    ("tests/integration/helpers/helper.py", None),
    ("data/unreferenced.bin", None),
    ("docs/guide.md", []),
], ids=["transitive", "basename-boundary", "conftest", "helper", "unknown", "document"])
def test_reaching_tests(changed, expected, reaching_select):
    assert reaching_select(changed) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
