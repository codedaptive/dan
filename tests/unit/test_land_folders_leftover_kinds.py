import pytest

from dan.landing.folders.differing_paths import differing_paths
from dan.model.git import Entry


HELLO = Entry("100644", "blob", "ce013625030ba8dba906f756967f9e9ca394464a")


@pytest.mark.parametrize(
    "files,tip,expected",
    [
        ({"a": b"hello\n"}, {"a": HELLO}, []),
        ({"a": b"changed"}, {"a": HELLO}, ["a"]),
        ({"z/new": b"x", "a/new": b"y"}, {}, ["a/new", "z/new"]),
        ({"link": b"hello\n"}, {"link": Entry("120000", "blob", HELLO.oid)}, []),
        ({".git": b"gitdir: gone", ".jin/x": b"x", "a/.ccting/x": b"x",
          "__pycache__/x": b"x", "a/.pytest_cache/x": b"x", ".codegraph/x": b"x"}, {}, []),
        ({"nested/.git": b"x", ".jin-other/x": b"x"}, {}, [".jin-other/x", "nested/.git"]),
    ],
    ids=["match", "different", "missing-sorted", "symlink", "ignored", "component-boundaries"],
)
def test_differing_paths(files, tip, expected):
    assert differing_paths(files, tip) == expected
