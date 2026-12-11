"""ccjin cover matching for squash paths."""
import importlib
from pathlib import Path

import pytest

setup = importlib.import_module("land-v55-setup")
module = setup.load_entry("in_cover_unit", Path(__file__).resolve().parents[2] /
                          "bin/land_v55/in_cover.py", run=None)


@pytest.mark.parametrize("covers, paths, expected", [
    pytest.param([], [], True, id="whole-repository"),
    pytest.param(["src"], ["src/deep/d.py"], True, id="directory-prefix"),
    pytest.param(["src/"], ["src/deep/d.py"], True, id="trailing-slash"),
    pytest.param(["*.py"], ["top.py"], True, id="top-level-glob"),
    pytest.param(["*.py"], ["src/a.py"], False, id="glob-does-not-cross-slash"),
    pytest.param(["src/*.py"], ["src/a.py"], True, id="component-glob"),
    pytest.param(["src/a.py/deep"], ["src/a.py"], False, id="cover-longer-than-path"),
    pytest.param(["Src"], ["src/a.py"], False, id="case-sensitive"),
    pytest.param(["lib", "src"], ["doc/a", "src/deleted.py"], True, id="any-cover-any-path"),
    pytest.param(["src"], ["src2/a.py"], False, id="component-boundary"),
])
def test_in_cover(covers, paths, expected):
    assert module.in_cover(covers, paths) is expected
