import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_zone_folder_paths_unit")


@pytest.mark.parametrize("at,own,tracked,disk,expected,zones,deps,roots,missing", [
    (None, ["src/*"], ["src/main.py"], ["src/main.py", "src/__pycache__/x.pyc"], ["src/main.py"], None, [], [], []),
    ("request-sha", ["src/*"], ["src/main.py"], ["src/main.py", "src/__pycache__/x.pyc"], ["src/main.py"], None, [], [], []),
    (None, ["src/main.py"], ["src/main.py"], ["app/jin.toml"], ["src/main.py"], None, [], [], []),
    (None, ["src/main.py"], ["src/main.py", "app/jin.toml"], [], ["src/main.py", "app/jin.toml"], None, [], [], []),
    (None, ["src/main.py"], ["src/main.py", "src/conftest.py"], [], ["src/main.py", "src/conftest.py"], None, [], [], []),
    (None, None, ["src/main.py"], [], ["src"], {"app": ["src", "gone.py"]}, [], [], ["gone.py"]),
    ("request-sha", ["src", "gone.py"], ["src/main.py"], [], ["src"], {"app": ["src", "gone.py"]}, [], [], ["gone.py"]),
    (None, ["src"], ["src/main.py"], [], ["src"], {"app": ["src", "tests/gone.py"]}, [], [], ["tests/gone.py"]),
    (None, ["src"], ["src/main.py"], [], ["src"], {"app": ["src"], "dep": ["dep/gone.py"]}, ["dep"], [], ["dep/gone.py"]),
    (None, ["src"], ["src/main.py"], [], ["src"], None, [], ["missing.toml"], ["missing.toml"]),
    (None, ["src", "new.py"], ["src/main.py"], [], ["src", "new.py"], {"app": ["src"]}, [], [], []),
    (None, None, ["lib/x.py", "app/a.py"], [], ["lib/", "./app"], {"app": ["lib/", "./app"]}, [], [], []),
    (None, None, ["a.py"], [], ["."], {"app": ["."]}, [], [], []),
    (None, None, ["a.py"], [], ["."], {"app": ["./"]}, [], [], []),
    (None, None, ["src/main.py"], [], ["src"], {"app": ["src", ""]}, [], [], [""]),
    ("request-sha", None, [], [], None, {"app": ["gone.py"]}, [], [], ["gone.py"]),
], ids=["ccwuji-zone-tip-glob", "ccwuji-explicit-glob", "ccwuji-untracked-jin",
        "ccwuji-tracked-jin", "ccwuji-tracked-conftest", "missing-zone-tip", "missing-zone-own-as-own",
        "missing-owned-test", "missing-dependency", "missing-root", "new-request-path",
        "normalised-present", "whole-repo-dot", "whole-repo-dot-slash", "empty-literal", "all-missing"])
def test_zone_folder_paths(tmp_path, monkeypatch, capsys, at, own, tracked, disk, expected, zones, deps, roots, missing):
    for name in disk:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    team = SimpleNamespace(repo=tmp_path, zones=zones or {"app": own},
                           c=lambda key, default: roots if key == "root_files" else default)
    def file_list(repo, rev):
        assert (repo, rev) == (tmp_path, at or "zone-sha")
        return tracked
    monkeypatch.setattr(cl.codeteam_jj, "file_list", file_list)
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="zone-sha\n")), raising=False)
    monkeypatch.setattr(cl, "lane_deps", Mock(return_value=deps))
    monkeypatch.setattr(cl, "lane_rec", Mock(return_value={"path": "app"}))
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=True))

    if expected is None:
        with pytest.raises(SystemExit):
            cl.zone_folder_paths(team, "app", own, at=at)
    else:
        try:
            paths = cl.zone_folder_paths(team, "app", own, at=at)
        except SystemExit:
            paths = None
        assert paths == expected
    stderr = capsys.readouterr().err
    for path in missing:
        assert sum(all(token in line for token in ("app", path, at or "zone-sha"))
                   for line in stderr.splitlines()) == 1
    if not missing:
        assert not stderr


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
