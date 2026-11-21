import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_batch_causes import batch_causes


def members(entry):
    return [(wo, "tip") for wo in entry["wos"]]


GROUP = [("p1", {"wos": ["a", "a2"], "files": ["shared", "src/a"]}),
         ("p2", {"wos": ["b"], "files": ["src/b"]}),
         ("p3", {"wos": ["c"], "files": ["shared"]}),
         ("p4", {"wos": ["d"], "files": ["shared"]})]


@pytest.mark.parametrize("key,files,conflicted,expected", [
    pytest.param("p4", ["shared"], set(), ["a", "a2", "c"], id="earlier-members"),
    pytest.param("p3", ["shared"], {"p1"}, [], id="conflicted-and-later"),
    pytest.param("p1", ["shared"], set(), [], id="first-entry"),
    pytest.param("p4", ["other"], set(), [], id="no-shared-file"),
])
def test_batch_causes(key, files, conflicted, expected):
    assert batch_causes(GROUP, key, files, conflicted, members) == expected
