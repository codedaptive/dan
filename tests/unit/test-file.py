#!/opt/homebrew/bin/python3 -u
"""Test-file recognition at landing's ownership boundary."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_test_file import TEST_MARKS, is_test_file


def test_is_test_file():
    rows = [
        *((path, (), True) for path in (
            "crates/tessera/tests/resolve/x.rs", "tests/unit/land-x.py",
            "packages/kits/K/Tests/KTests/FooTests.swift", "a/__tests__/foo.js", "a/test/foo.rb",
            "a/b/foo_test.go", "a/foo_tests.py", "a/FooTests.swift", "a/test_thing.py",
            "rust/src/tests.rs", "crates/x/src/foo/tests.rs")),
        *((path, (), False) for path in (
            "src/contest.rs", "src/testing.rs", "crates/a/src/lib.rs", "src/tests", "src/test.txt",
            "rust/src/attests.rs", "rust/src/tests_util.rs", "rust/src/lib.rs")),
        ("spec/x.rb", ["spec/**"], True),
        ("other/x.rb", ["spec/**"], False),
    ]
    for path, patterns, expected in rows:
        result = is_test_file(path, patterns) if patterns else is_test_file(path)
        assert result is expected, path


def test_legacy_marks():
    assert TEST_MARKS == ("/tests/", "/Tests/", "_tests.", "_test.", "Tests.swift", "/test/")


failed = 0
for name, test in list(globals().items()):
    if name.startswith("test_") and callable(test):
        try:
            test()
            print(f"PASS {name}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
print(f"{failed} failed" if failed else "all passed")
sys.exit(bool(failed))
