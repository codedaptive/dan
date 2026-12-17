# codechi:test zut
"""Test-file recognition at landing's ownership boundary."""
from dan.paths.testfile_rules import TEST_MARKS, is_test_file, misplaced_test_modules


def test_misplaced_test_modules():
    bad = ["paths/test_files.py", "other_test.py", "testing/a_tests.py", "team/spec_case.py"]
    good = ["paths/testfile_rules.py", "tests/test_x.py", "a/__tests__/nested/spec_case.py", "Tests/a_tests.py"]
    assert misplaced_test_modules(bad + good, ["spec_*.py"]) == bad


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


def test_moves_ignore_folder_names():
    assert not is_test_file("tests/asset.txt", include_folders=False)
    assert is_test_file("tests/asset.txt", ["tests/*.txt"], include_folders=False)
