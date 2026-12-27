# codechi:test zut
"""D486: changed Cargo.lock packages and their workspace dependants."""

import pytest

from dan.testsel.cargo import lock_changed_folders  # noqa: E402


member = '\n[[package]]\nname = "tool-status"\nversion = "0.1.0"\n'
base = '[[package]]\nname = "extract-base"\nversion = "0.1.0"\n'
direct = ('\n[[package]]\nname = "a"\nversion = "0.1.0"\ndependencies = ["serde"]\n'
          '[[package]]\nname = "b"\nversion = "0.1.0"\ndependencies = ["a"]\n'
          '[[package]]\nname = "c"\nversion = "0.1.0"\n'
          '[[package]]\nname = "serde"\nversion = "1.0.1"\nsource = "registry+https://example.invalid/index"\n')
through = ('\n[[package]]\nname = "c"\nversion = "0.1.0"\ndependencies = ["middle"]\n'
           '[[package]]\nname = "middle"\nversion = "1.0.0"\nsource = "registry+https://example.invalid/index"\n'
           'dependencies = ["leaf"]\n[[package]]\nname = "leaf"\nversion = "1.0.1"\n'
           'source = "registry+https://example.invalid/index"\n')
versions = ('\n[[package]]\nname = "a"\nversion = "0.1.0"\ndependencies = ["foo 1.0.0"]\n'
            '[[package]]\nname = "c"\nversion = "0.1.0"\ndependencies = ["foo 2.0.0"]\n'
            '[[package]]\nname = "foo"\nversion = "1.0.0"\nsource = "registry+https://example.invalid/index"\n'
            '[[package]]\nname = "foo"\nversion = "2.0.0"\nsource = "registry+https://example.invalid/index"\n')
qualified = ('\n[[package]]\nname = "a"\nversion = "0.1.0"\n'
             'dependencies = ["foo 1.0.0 (git+https://example.invalid/foo)"]\n'
             '[[package]]\nname = "foo"\nversion = "1.0.0"\nsource = "git+https://example.invalid/foo"\n'
             'checksum = "old"\n')
sorted_folders = ('\n[[package]]\nname = "z"\nversion = "1.0.0"\n'
                  '[[package]]\nname = "a"\nversion = "1.0.0"\n'
                  '[[package]]\nname = "b"\nversion = "1.0.0"\n')
unknown = ('\n[[package]]\nname = "a"\nversion = "1.0.0"\ndependencies = ["foo"]\n'
           '[[package]]\nname = "foo"\nversion = "1.0.0"\n'
           'source = "registry+https://example.invalid/index"\nchecksum = "old"\n')
sources = ('\n[[package]]\nname = "a"\nversion = "0.1.0"\n'
           'dependencies = ["foo 1.0.0 (registry+https://example.invalid/index)"]\n'
           '[[package]]\nname = "c"\nversion = "0.1.0"\n'
           'dependencies = ["foo 1.0.0 (git+https://example.invalid/foo)"]\n'
           '[[package]]\nname = "foo"\nversion = "1.0.0"\n'
           'source = "registry+https://example.invalid/index"\nchecksum = "registry"\n'
           '[[package]]\nname = "foo"\nversion = "1.0.0"\n'
           'source = "git+https://example.invalid/foo"\nchecksum = "old"\n')
a = '[[package]]\nname = "a"\nversion = "1.0.0"\n'
root = '[[package]]\nname = "root"\nversion = "0.1.0"\n'
rows = [
    ("member-gains-dependency", member + base, member + 'dependencies = ["extract-base"]\n' + base,
     {"tool-status": "crates/tool-status"}, (["crates/tool-status"], None)),
    ("registry-direct-transitive", direct, direct.replace('version = "1.0.1"', 'version = "1.0.2"'),
     {"a": "crates/a", "b": "crates/b", "c": "crates/c"}, (["crates/a", "crates/b"], None)),
    ("registry-through-registry", through, through.replace('version = "1.0.1"', 'version = "1.0.2"'),
     {"c": "crates/c"}, (["crates/c"], None)),
    ("identical", a, a, {}, ([], None)),
    ("unparseable-old", '[[package]', '', {}, (None, "unreadable-lock")),
    ("unparseable-new", '', '[[package]', {}, (None, "unreadable-lock")),
    ("missing-folder", '', a, {}, (None, "unplaced-package:a")),
    ("missing-folders-sorted", '', sorted_folders, {"b": "crates/b"}, (["crates/b"], "unplaced-package:a,z")),
    ("duplicate-name-both-folders", '', '[[package]]\nname = "case"\nversion = "1.0.0"\n',
     {"case": ("fixtures/x", "fixtures/y")}, (["fixtures/x", "fixtures/y"], None)),
    ("duplicate-name-root", '', '[[package]]\nname = "case"\nversion = "1.0.0"\n',
     {"case": (".", "fixtures/y")}, ([".", "fixtures/y"], None)),
    ("dependency-version", versions, versions.replace('foo 2.0.0', 'foo 2.0.1').replace('version = "2.0.0"', 'version = "2.0.1"'),
     {"a": "crates/a", "c": "crates/c"}, (["crates/c"], None)),
    ("removed-member", '[[package]]\nname = "gone"\nversion = "0.1.0"\n', '',
     {"gone": "crates/gone"}, (["crates/gone"], None)),
    ("root-folder", '', root, {"root": "."}, (["."], None)),
    ("empty-folder", '', root, {"root": ""}, ([""], None)),
    ("checksum", a + 'checksum = "old"\n', a + 'checksum = "new"\n', {"a": "crates/a"}, (["crates/a"], None)),
    ("qualified-source", qualified, qualified.replace('checksum = "old"', 'checksum = "new"'),
     {"a": "crates/a"}, (["crates/a"], None)),
    ("sorted-unique", sorted_folders, sorted_folders.replace('version = "1.0.0"', 'version = "1.0.1"'),
     {"z": "crates/z", "a": "crates/a", "b": "crates/a"}, (["crates/a", "crates/z"], None)),
    ("external-unknown-member", unknown, unknown.replace('checksum = "old"', 'checksum = "new"'), {},
     (None, "unplaced-package:a")),
    ("missing-version", '', '[[package]]\nname = "a"\n', {"a": "crates/a"}, (None, "unreadable-lock")),
    ("missing-name", '', '[[package]]\nversion = "1.0.0"\n', {"a": "crates/a"}, (None, "unreadable-lock")),
    ("package-not-table-list", '', 'package = ["a"]\n', {"a": "crates/a"}, (None, "unreadable-lock")),
    ("non-string-dependency", '', a + 'dependencies = [1]\n', {"a": "crates/a"}, (None, "unreadable-lock")),
    ("different-sources", sources, sources.replace('checksum = "old"', 'checksum = "new"'),
     {"a": "crates/a", "c": "crates/c"}, (["crates/c"], None)),
]


@pytest.mark.parametrize("case,old,new,folders,expected", rows, ids=[row[0] for row in rows])
def test_lock_changed_folders(case, old, new, folders, expected):
    assert lock_changed_folders(old, new, folders) == expected, case
