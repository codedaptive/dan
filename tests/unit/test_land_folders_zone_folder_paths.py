# codechi:test zit
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders import paths as sparse
from dan.program.wujiflow import workflow
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("at,own,tracked,disk,expected,zones,deps,roots,missing", [
    (None, ["src/*"], ["src/main.py"], ["src/main.py", "src/__pycache__/x.pyc"], ["src/main.py"], None, [], [], []),
    ("request-sha", ["src/*"], ["src/main.py"], ["src/main.py", "src/__pycache__/x.pyc"], ["src/main.py"], None, [], [], []),
    (None, ["src/main.py"], ["src/main.py"], ["app/jin.toml"], ["src/main.py"], None, [], [], []),
    (None, ["src/main.py"], ["src/main.py", "app/jin.toml"], [], ["src/main.py"], None, [], [], []),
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


@pytest.mark.parametrize("explicit", [None, ["app/Cargo.toml", "app/src"]])
def test_locked_build_keeps_dependencies_and_root_inputs(tmp_path, explicit):
    ports = folder_case(tmp_path)
    roots = ["Cargo.toml", "Cargo.lock", "Makefile", "scripts"]
    team = SimpleNamespace(repo=tmp_path, m={"lanes": [{"name": "app", "path": "app", "deps": ["lib"]}]},
                           zones={"app": ["app"], "lib": ["lib"]}, c={"root_files": roots}.get)
    ports.history.file_list = Mock(return_value=["app/Cargo.toml", "app/src/main.rs", "lib/src/lib.rs",
                                                  *roots[:3], "scripts/build.sh", "other/hidden"])
    ports.git_history.blob = Mock(return_value=b"")
    assert sparse.zone_folder_paths(ports, team, "app", explicit, at="tip") == [*(explicit or ["app"]), "lib", *roots]


@pytest.mark.parametrize("tracked,zones,own,expected", [
    pytest.param(
        ["Cargo.toml", "Cargo.lock", "crates/a/Cargo.toml", "crates/a/src/lib.rs",
         "crates/a/tests/t.rs", "crates/a/docs/x.md"],
        ["crates/a/docs", "crates/a/tests"], ["crates/a/docs/x.md"],
        ["crates/a/docs/x.md", "crates/a/tests", "crates/a/src", "crates/a/Cargo.toml", "Cargo.toml", "Cargo.lock"],
        id="docs-only-crate",
    ),
    pytest.param(
        ["crates/a/src/lib.rs", "crates/a/tests/t.rs", "crates/a/docs/x.md"],
        ["crates/a/docs", "crates/a/tests"], ["crates/a/docs/x.md"],
        ["crates/a/docs/x.md", "crates/a/tests"], id="non-rust",
    ),
    pytest.param(
        ["outer/Cargo.toml", "outer/src/lib.rs", "outer/inner/Cargo.toml", "outer/inner/src/lib.rs",
         "outer/inner/docs/x.md"],
        ["outer/inner/docs"], ["outer/inner/docs/x.md"],
        ["outer/inner/docs/x.md", "outer/inner/src", "outer/inner/Cargo.toml", "outer/Cargo.toml"],
        id="nested-crates",
    ),
    pytest.param(
        ["Cargo.toml", "Cargo.lock", "src/lib.rs", "docs/x.md"], ["docs"], ["docs/x.md"],
        ["docs/x.md", "src", "Cargo.toml", "Cargo.lock"], id="root-crate",
    ),
    pytest.param(
        ["Cargo.toml", "Cargo.lock", "crates/a/Cargo.toml", "crates/a/src/lib.rs",
         "crates/a/docs/x.md", "crates/a/conftest.py", "conftest.py"],
        ["crates/a", "Cargo.toml"], ["crates/a", "Cargo.toml"],
        ["crates/a", "Cargo.toml", "Cargo.lock", "conftest.py"], id="covered-paths-and-conftest",
    ),
    pytest.param(
        ["Cargo.toml", "Cargo.lock", "src/lib.rs"], ["."], None, ["."], id="whole-tree",
    ),
])
def test_zone_folder_paths_crates(tmp_path, tracked, zones, own, expected):
    ports = folder_case(tmp_path)
    team = SimpleNamespace(repo=tmp_path, m={"lanes": [{"name": "app", "path": "app"}]},
                           zones={"app": zones}, c=lambda key, default: default)
    ports.history.file_list = Mock(return_value=tracked)
    ports.git_history.blob = Mock(return_value=b"")
    assert sparse.zone_folder_paths(ports, team, "app", own, at="tip") == expected


RUST_FILES = {
    "Cargo.toml": '[workspace]\nmembers = ["crates/a"]\n',
    "Cargo.lock": 'version = 3\n',
    "crates/a/Cargo.toml": '[package]\nname = "a"\nversion = "0.1.0"\nedition = "2021"\n',
    "crates/a/src/lib.rs": 'pub fn answer() -> u32 { 42 }\n',
    "crates/a/tests/t.rs": '#[test]\nfn works() { assert_eq!(a::answer(), 42); }\n',
    "crates/a/docs/x.md": 'Documentation\n',
}
PYTHON_FILES = {name: "" for name in (
    "conftest.py", "tests/conftest.py", "tests/integration/conftest.py", "tests/integration/test_x.py",
    "tests/unit/conftest.py", "tests/unit/test_y.py")}


@pytest.mark.parametrize("files,owns,own,expected", [
    pytest.param({"[slug]/file": "", "s/file": "", "l/file": "", "u/file": "", "g/file": ""},
                 ["other"], ["[slug]"], ["[slug]"], id="literal-bracket-request"),
    pytest.param({"[slug]/file": "", "s/file": "", "l/file": "", "u/file": "", "g/file": ""},
                 ["[slug]"], None, ["[slug]"], id="literal-bracket-owns"),
    pytest.param({"a*b/file": "", "ab/file": "", "axb/file": ""},
                 ["other"], ["a*b"], ["a*b"], id="literal-star-request"),
    pytest.param({"a*b/file": "", "ab/file": "", "axb/file": ""},
                 ["a*b"], None, ["a*b"], id="literal-star-owns"),
    pytest.param({"req/file": ""}, ["other"], [":req"], [":req"], id="new-colon-request"),
    pytest.param({"s/file": ""}, ["other"], ["[slug]"], ["[slug]"], id="new-bracket-request"),
    pytest.param({"app/test_a.py": "", "app/other.py": ""}, ["app/test_*"], None,
                 ["app/test_a.py"], id="wildcard-owns"),
    pytest.param(RUST_FILES, ["crates/a/docs", "crates/a/tests"], ["crates/a/docs/x.md"],
                 ["crates/a/docs/x.md", "crates/a/tests", "crates/a/src", "crates/a/Cargo.toml", "Cargo.toml",
                  "Cargo.lock"], id="rust-docs-cut"),
    pytest.param(PYTHON_FILES, ["tests/integration/test_x.py"], ["tests/integration/test_x.py"],
                 ["tests/integration/test_x.py", "conftest.py", "tests/conftest.py", "tests/integration/conftest.py"],
                 id="test-file-cut-holds-conftests"),
    pytest.param(PYTHON_FILES, ["tests/integration"], ["tests/integration"],
                 ["tests/integration", "conftest.py", "tests/conftest.py"], id="test-folder-cut-holds-conftests"),
])
def test_cut_paths_from_real_commit(tmp_path, files, owns, own, expected):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    for args in (("init", "-q"), ("config", "user.name", "Test"),
                 ("config", "user.email", "test@example.invalid"), ("add", "."),
                 ("commit", "-qm", "fixture")):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    team = SimpleNamespace(repo=tmp_path, m={"lanes": [{"name": "app", "path": "app"}]}, zones={"app": owns},
                           c=lambda key, default: default)
    history = workflow()
    ports = SimpleNamespace(history=history, git_history=history.git)
    assert sparse.zone_folder_paths(ports, team, "app", own, at="HEAD") == expected
