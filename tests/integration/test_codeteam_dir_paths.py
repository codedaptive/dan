# codechi:test zit
"""dan.zone.selection.dir_paths alone (D526): a DIR is itself; the repo root, in any spelling, is the lane's owned
paths from CODETEAM_OWNS, glob-expanded; the root with no owned paths is refused. cmd_test_one with it: the
zone-tool test-one tests (tests/zone/unit/test_zone_tool_*.py,
tests/zone/integration/test_zone_cli.py).
"""
import pytest

import dan.zone.selection as module


@pytest.fixture
def repo(tmp_path, shared_files):
    for rel in ("zone", "tests/unit", "share/b.py", "share/a.py", "share/c.sh"):
        path = tmp_path / rel
        if path.suffix:
            shared_files.ensure_folder(path.parent)
            shared_files.write(path, "")
        else:
            shared_files.ensure_folder(path)
    return tmp_path


@pytest.mark.parametrize("spelling,environ,expected", [
    pytest.param("tests/unit", {"CODETEAM_OWNS": "share/*.py"}, [("tests/unit", False)], id="folder"),
    *[pytest.param(spelling, {"CODETEAM_OWNS": "tests/unit:share/*.py"},
                   [("tests/unit", True), ("share/a.py", True), ("share/b.py", True)], id=f"root-{spelling}")
      for spelling in (".", "./", "zone/..", "ROOT")],
    pytest.param(".", {"CODETEAM_OWNS": ":share/c.sh::missing/*:"}, [("share/c.sh", True)], id="empty-and-unmatched"),
    pytest.param(".", {}, None, id="missing-owns-0"),
])
def test_dir_paths(repo, capsys, spelling, environ, expected, shared_files):
    target = str(repo) if spelling == "ROOT" else spelling
    assert module.dir_paths(target, repo, environ, emit=print, canonical=shared_files.resolve,
                            matches=lambda root, pat: shared_files.glob(pat, root_dir=root)) == expected
    if expected is None:
        output = capsys.readouterr().out
        for token in ("DIR=.", "CODETEAM_OWNS", "empty"):
            assert token in output


def test_each_entrys_matches_come_back_sorted_whatever_order_glob_gives(repo, shared_files):
    # glob's order is the file system's; a temp folder's is often sorted already, so glob here gives it reversed.
    def reversed_matches(root, pattern):
        return sorted(shared_files.glob(pattern, root_dir=root), reverse=True)

    got = module.dir_paths(".", repo, {"CODETEAM_OWNS": "share/*:tests/unit"},
                           matches=reversed_matches, emit=print, canonical=shared_files.resolve)
    assert got == [("share/a.py", True), ("share/b.py", True), ("share/c.sh", True), ("tests/unit", True)]

