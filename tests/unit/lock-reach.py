#!/opt/homebrew/bin/python3 -u
"""D486: changed Cargo.lock packages and their workspace dependants."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "share"))
from codeteam_lock_reach import lock_changed_folders  # noqa: E402


def test_lock_changed_folders():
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
         {"tool-status": "crates/tool-status"}, ["crates/tool-status"]),
        ("registry-direct-transitive", direct, direct.replace('version = "1.0.1"', 'version = "1.0.2"'),
         {"a": "crates/a", "b": "crates/b", "c": "crates/c"}, ["crates/a", "crates/b"]),
        ("registry-through-registry", through, through.replace('version = "1.0.1"', 'version = "1.0.2"'),
         {"c": "crates/c"}, ["crates/c"]),
        ("identical", a, a, {}, []),
        ("unparseable-old", '[[package]', '', {}, None),
        ("unparseable-new", '', '[[package]', {}, None),
        ("missing-folder", '', a, {}, None),
        ("none-folder", '', a, {"a": None}, None),
        ("dependency-version", versions, versions.replace('foo 2.0.0', 'foo 2.0.1').replace('version = "2.0.0"', 'version = "2.0.1"'),
         {"a": "crates/a", "c": "crates/c"}, ["crates/c"]),
        ("removed-member", '[[package]]\nname = "gone"\nversion = "0.1.0"\n', '',
         {"gone": "crates/gone"}, ["crates/gone"]),
        ("root-folder", '', root, {"root": "."}, None),
        ("empty-folder", '', root, {"root": ""}, None),
        ("checksum", a + 'checksum = "old"\n', a + 'checksum = "new"\n', {"a": "crates/a"}, ["crates/a"]),
        ("qualified-source", qualified, qualified.replace('checksum = "old"', 'checksum = "new"'),
         {"a": "crates/a"}, ["crates/a"]),
        ("sorted-unique", sorted_folders, sorted_folders.replace('version = "1.0.0"', 'version = "1.0.1"'),
         {"z": "crates/z", "a": "crates/a", "b": "crates/a"}, ["crates/a", "crates/z"]),
        ("external-unknown-member", unknown, unknown.replace('checksum = "old"', 'checksum = "new"'), {}, None),
        ("missing-version", '', '[[package]]\nname = "a"\n', {"a": "crates/a"}, None),
        ("missing-name", '', '[[package]]\nversion = "1.0.0"\n', {"a": "crates/a"}, None),
        ("package-not-table-list", '', 'package = ["a"]\n', {"a": "crates/a"}, None),
        ("non-string-dependency", '', a + 'dependencies = [1]\n', {"a": "crates/a"}, None),
        ("different-sources", sources, sources.replace('checksum = "old"', 'checksum = "new"'),
         {"a": "crates/a", "c": "crates/c"}, ["crates/c"]),
    ]
    for case, old, new, folders, expected in rows:
        assert lock_changed_folders(old, new, folders) == expected, case


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
            except AssertionError:
                print(f"FAIL {name}")
                raise
            print(f"PASS {name}")
    print("all passed")
