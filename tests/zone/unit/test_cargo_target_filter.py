# codechi:test zut
import pytest

from dan.zone.cargo_target_filter import cargo_target_filter


@pytest.mark.parametrize("path,expected", [
    ("crates/f/tests/t/repeat.rs", ("crates/f/tests/t", "repeat::")),
    ("crates/f/tests/t/a/b.rs", ("crates/f/tests/t", "a::b::")),
    ("crates/f/tests/t/main.rs", ("crates/f/tests/t", "")),
    ("crates/f/tests/t/a/mod.rs", ("crates/f/tests/t", "a::")),
    ("crates/f/tests/repeat.rs", None),
    ("crates/f/src/x.rs", None),
    ("crates/x/src/tests/a/b.rs", None),
    ("crates/f/tests/t/test_a.py", None),
], ids=["nested", "nested-modules", "main", "mod", "top-level", "no-tests", "src-tests", "non-rust"])
def test_cargo_target_filter(path, expected):
    assert cargo_target_filter(path) == expected
