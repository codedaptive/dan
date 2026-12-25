# codechi:test zut
import errno

import pytest

from dan.model.errors import FileError
from dan.zone.clean_tree import clean_tree


@pytest.mark.parametrize(
    "content,links,tracked,removed,kept,freed,failing,exit_code",
    [
        pytest.param(
            {"root/pkg/sub/__pycache__/m.pyc": "abc", "root/web/node_modules/dep/i.js": "hello",
             "root/target/out": "1234567", "root/pkg/keep": "keep"},
            {}, [], ["pkg/sub/__pycache__", "web/node_modules", "target"], ["root/pkg/keep"], 15, [], 0,
            id="nested-and-top-level",
        ),
        pytest.param(
            {"outside/node_modules/f": "outside"}, {"root/ext": "outside", "root/target": "outside"},
            [], [], ["outside/node_modules/f"], 0, [], 0, id="symlink-not-followed-or-removed",
        ),
        pytest.param(
            {"root/.git/__pycache__/x": "git"}, {}, [], [], ["root/.git/__pycache__/x"], 0, [], 0,
            id="git-not-entered",
        ),
        pytest.param({}, {}, [], [], [], 0, [], 0, id="nothing-matched"),
        pytest.param(
            {"root/__pycache__/x": "ab", "other/__pycache__/x": "outside"}, {}, [], ["__pycache__"],
            ["other/__pycache__/x"], 2, [], 0, id="sibling-zone-untouched",
        ),
        pytest.param(
            {"root/target/src.rs": "tracked", "root/target/__pycache__/x": "abc",
             "root/pkg/__pycache__/y": "hello"}, {}, ["target/src.rs"],
            ["target/__pycache__", "pkg/__pycache__"], ["root/target/src.rs"], 8, [], 0,
            id="tracked-folder-kept-and-descended",
        ),
        pytest.param(
            {"root/__pycache__/x": "ab", "root/target/out": "1234567",
             "root/web/node_modules/dep/i.js": "hello"}, {}, [], ["target", "web/node_modules"],
            [], 12, ["__pycache__"], 1, id="remove-failure-continues",
        ),
    ],
)
def test_clean_tree(zone_ports, tmp_path, capsys, monkeypatch, content, links, tracked, removed, kept, freed,
                    failing, exit_code):
    files = zone_ports.files
    root = tmp_path / "root"
    files.ensure_folder(root)
    zone_ports.git.init(str(root))
    zone_ports.cwd = root
    for path, text in content.items():
        path = tmp_path / path
        files.ensure_folder(path.parent)
        files.write_text(path, text)
    for path in tracked:
        zone_ports.git.working(str(root)).files[path] = files.read_text(root / path).encode()
    zone_ports.git.stage(str(root), tracked)
    for path, target in links.items():
        files.symlink(tmp_path / path, tmp_path / target)

    sizes = {str(root / "pkg/sub/__pycache__"): 3, str(root / "web/node_modules"): 5,
             str(root / "target"): 7, str(root / "__pycache__"): 2,
             str(root / "target/__pycache__"): 3, str(root / "pkg/__pycache__"): 5}
    folder_bytes = lambda files, folders: {
        str(folder): sizes.get(str(folder), 0) if files.is_dir(folder) else 0 for folder in folders}
    remove_tree = files.remove_tree

    def remove_or_fail(folder):
        if str(folder.relative_to(root)) in failing:
            raise FileError(errno.EACCES, "Permission denied", str(folder))
        remove_tree(folder)

    monkeypatch.setattr(files, "remove_tree", remove_or_fail)
    assert clean_tree(str(root), folder_bytes, ports=zone_ports) == exit_code
    output = capsys.readouterr()
    lines = output.out.splitlines()
    assert lines[-1] == f"zone-clean: freed {freed} bytes"
    for path in tracked:
        assert f"zone-clean: kept {(root / path).parent.relative_to(root)} (holds tracked files)" in lines
    for path in removed:
        assert not files.exists(root / path)
        assert f"zone-clean: removed {path} ({sizes[str(root / path)]} bytes)" in lines[:-1]
    for path in failing:
        assert files.exists(root / path)
        assert any(line.startswith(f"zone-clean: could not remove {path}: ") for line in output.err.splitlines())
        assert not any(line.startswith(f"zone-clean: removed {path} (") for line in lines)
    for path in kept:
        assert files.exists(tmp_path / path)
    for path in links:
        assert files.is_link(tmp_path / path)


@pytest.mark.parametrize(
    "root_kind",
    [pytest.param("empty", id="empty"), pytest.param("slash", id="filesystem-root"),
     pytest.param("subfolder", id="not-worktree-top"), pytest.param("symlink", id="symlink-root"),
     pytest.param("other", id="different-checkout"), pytest.param("nogit", id="not-git-work-tree")],
)
def test_clean_tree_refuses(zone_ports, tmp_path, capsys, root_kind):
    files = zone_ports.files
    root = (tmp_path.parent / f"{tmp_path.name}-nogit" if root_kind == "nogit" else tmp_path) / "root"
    folder = root / "sub" if root_kind == "subfolder" else root
    files.ensure_folder(folder / "__pycache__")
    files.write_text(folder / "__pycache__" / "x", "keep")
    if root_kind != "nogit":
        zone_ports.git.init(str(root))
    zone_ports.cwd = root
    link = tmp_path / "linked"
    if root_kind == "symlink":
        files.symlink(link, root)
    if root_kind == "other":
        zone_ports.cwd = tmp_path / "other"
        files.ensure_folder(zone_ports.cwd)
        zone_ports.git.init(str(zone_ports.cwd))
    candidates = {"empty": ["", None], "slash": ["/"], "subfolder": [str(folder)],
                  "symlink": [str(link)], "other": [str(root)], "nogit": [str(root)]}[root_kind]

    for candidate in candidates:
        assert clean_tree(candidate, lambda files, folders: dict.fromkeys(map(str, folders), 0), ports=zone_ports) == 2
        output = capsys.readouterr()
        assert "REFUSED:" in output.out + output.err
        assert files.read_text(folder / "__pycache__" / "x") == "keep"
