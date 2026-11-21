"""share/codeteam_dir_paths.py alone (D526): a DIR is itself; the repo root, in any spelling, is the lane's owned
paths from CODETEAM_OWNS, glob-expanded; the root with no owned paths is refused. cmd_test_one with it: the
zone-tool test-one tests (zone/zone_tool/tests/unit/test_zone_tool_*.py,
zone/zone_tool/tests/integration/zone-tool-kinds.py, zone/zone_tool/tests/integration/zone-tool-rit-selector.py,
zone/tests/zone-test-one.sh).
"""
import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("codeteam_dir_paths", ROOT / "share" / "codeteam_dir_paths.py")
module = importlib.util.module_from_spec(spec)
dont_write_bytecode = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = dont_write_bytecode


@pytest.fixture
def repo(tmp_path):
    for rel in ("zone", "tests/unit", "share/b.py", "share/a.py", "share/c.sh"):
        path = tmp_path / rel
        if path.suffix:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")
        else:
            path.mkdir(parents=True)
    return tmp_path


@pytest.mark.parametrize("spelling,environ,expected", [
    pytest.param("tests/unit", {"CODETEAM_OWNS": "share/*.py"}, [("tests/unit", False)], id="folder"),
    *[pytest.param(spelling, {"CODETEAM_OWNS": "tests/unit:share/*.py"},
                   [("tests/unit", True), ("share/a.py", True), ("share/b.py", True)], id=f"root-{spelling}")
      for spelling in (".", "./", "zone/..", "ROOT")],
    pytest.param(".", {"CODETEAM_OWNS": ":share/c.sh::missing/*:"}, [("share/c.sh", True)], id="empty-and-unmatched"),
    *[pytest.param(".", environ, None, id=f"missing-owns-{index}")
      for index, environ in enumerate(({}, {"CODETEAM_OWNS": ""}, {"CODETEAM_OWNS": "::"}))],
])
def test_dir_paths(repo, capsys, spelling, environ, expected):
    target = str(repo) if spelling == "ROOT" else spelling
    assert module.dir_paths(target, repo, environ) == expected
    if expected is None:
        output = capsys.readouterr().out
        for token in ("DIR=.", "repo root", "CODETEAM_OWNS is empty", "set CODETEAM_OWNS", "give DIR a folder"):
            assert token in output


def test_each_entrys_matches_come_back_sorted_whatever_order_glob_gives(repo, monkeypatch):
    # glob's order is the file system's; a temp folder's is often sorted already, so glob here gives it reversed.
    real = module.glob.glob
    monkeypatch.setattr(module.glob, "glob", lambda pattern, root_dir=None: sorted(real(pattern, root_dir=root_dir),
                                                                                  reverse=True))
    got = module.dir_paths(".", repo, {"CODETEAM_OWNS": "share/*:tests/unit"})
    assert got == [("share/a.py", True), ("share/b.py", True), ("share/c.sh", True), ("tests/unit", True)]

