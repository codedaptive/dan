# codechi:test zut
import pytest

from dan.hooks.patch_paths import patch_paths


@pytest.mark.parametrize("patch,expected", [
    ("*** Add File: a.py\n*** Update File: b.py\n*** Delete File: c.py\n*** Move to: d.py\n", ["a.py", "b.py", "c.py", "d.py"]),
    ("  *** Update File: a.py  \n*** Move to: b.py\n*** Update File: a.py\n", ["a.py", "b.py"]),
    ("*** Begin Patch\n+*** Add File: not-a-header\n*** End Patch\n", []),
])
def test_patch_paths(patch, expected):
    assert patch_paths(patch) == expected
