from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders import paths as sparse
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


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
    ports = folder_case(tmp_path)
    for name in disk:
        path = tmp_path / name
        ports.files.ensure_folder(path.parent)
        ports.files.write(path, b"")
    team = SimpleNamespace(repo=tmp_path, m={"lanes": [{"name": "app", "path": "app", "deps": deps}]}, zones=zones or {"app": own},
                           c=lambda key, default: roots if key == "root_files" else default)
    def file_list(repo, rev):
        assert (repo, rev) == (tmp_path, at or "zone-sha")
        return tracked
    ports.history.file_list = file_list
    ports.git = Mock(return_value=SimpleNamespace(returncode=0, stdout="zone-sha\n"))
    monkeypatch.setattr(sparse, "runs_ccjin", lambda team: True)

    if expected is None:
        with pytest.raises(SystemExit):
            sparse.zone_folder_paths(ports, team, "app", own, at=at)
    else:
        try:
            paths = sparse.zone_folder_paths(ports, team, "app", own, at=at)
        except SystemExit:
            paths = None
        assert paths == expected
    stderr = capsys.readouterr().err
    for path in missing:
        assert sum(all(token in line for token in ("app", path, at or "zone-sha"))
                   for line in stderr.splitlines()) == 1
    if not missing:
        assert not stderr


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, sparse, 'git')


def test_covered_paths_are_expanded_once_on_the_request_commit(tmp_path, monkeypatch):
    ports = folder_case(tmp_path)
    team = SimpleNamespace(repo=tmp_path, zones={"app": ["app"]}, m={"lanes": []}, c=lambda key, default: default)
    ports.history.file_list = Mock(return_value=["app/source", "scripts/interface/i.sh", "tests/test_app.py"])
    covers = Mock(return_value=["scripts/interface/", "tests/test*.py", "gone", "app"])
    monkeypatch.setattr(sparse, "cover_paths", covers)
    monkeypatch.setattr(sparse, "runs_ccjin", lambda _: True)
    assert sparse.zone_folder_paths(ports, team, "app", ["app"], at="tip", checks_folder=tmp_path) == [
        "app", "scripts/interface", "tests/test_app.py"]
    ports.history.file_list.assert_called_once_with(tmp_path, "tip")
    assert covers.call_count == 1 and covers.call_args.args[:2] == (ports, tmp_path)


@pytest.mark.parametrize("explicit", [None, ["app/Cargo.toml", "app/src"]])
def test_locked_build_keeps_dependencies_and_root_inputs(tmp_path, explicit):
    ports = folder_case(tmp_path)
    roots = ["Cargo.toml", "Cargo.lock", "Makefile", "scripts"]
    team = SimpleNamespace(repo=tmp_path, m={"lanes": [{"name": "app", "path": "app", "deps": ["lib"]}]},
                           zones={"app": ["app"], "lib": ["lib"]}, c={"root_files": roots}.get)
    ports.history.file_list = Mock(return_value=["app/Cargo.toml", "app/src/main.rs", "lib/src/lib.rs",
                                                  *roots[:3], "scripts/build.sh", "other/hidden"])
    assert sparse.zone_folder_paths(ports, team, "app", explicit, at="tip") == [*(explicit or ["app"]), "lib", *roots]
