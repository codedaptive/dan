# codechi:test zut
import pytest

from dan.review.changes import diff_ranges


@pytest.mark.parametrize("diff,expected", [
    pytest.param('--- a/a.py\n+++ b/a.py\n@@ -1 +2,3 @@\n+x\n+y\n+z\n@@ -9 +12 @@\n+x\n',
                 {"a.py": [(2, 4), (12, 12)]}, id="added-and-default-length"),
    pytest.param('--- a/a.py\n+++ b/a.py\n@@ -5,2 +4,0 @@\n-x\n-y\n', {"a.py": [(4, 4)]}, id="deletion"),
    pytest.param('--- a/a.py\n+++ b/a.py\n@@ -1 +2 @@\n+x\n--- a/b.py\n+++ b/b.py\n@@ -3 +4,2 @@\n+y\n+z\n',
                 {"a.py": [(2, 2)], "b.py": [(4, 5)]}, id="separate-files"),
    pytest.param('--- a/removed.py\n+++ /dev/null\n@@ -1,2 +0,0 @@\n-x\n-y\n', {"removed.py": []}, id="deleted-file"),
])
def test_diff_ranges(diff, expected):
    assert diff_ranges(diff) == expected
