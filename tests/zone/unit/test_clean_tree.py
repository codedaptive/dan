# codechi:test zut
import errno
import json

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import FileError
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.zone.clean_tree import clean_tree
from dan.zone.cmd_clean import cmd_clean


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

    lock_path = tmp_path / "state/codeteam-zit-zone%2Fz.lock"
    files.ensure_folder(lock_path.parent)
    zone_ports.zit_lock = lambda resolved: ("z", lock_path)
    holder = files.lock(lock_path, timeout=0)
    assert holder is not None
    try:
        files.write_locked(holder, '{"pid": 4321, "command": "codeteam-land zit z", "since": "2026-01-01T00:00:00Z"}')
        for candidate in candidates:
            assert clean_tree(candidate, lambda files, folders: dict.fromkeys(map(str, folders), 0), ports=zone_ports) == 2
            output = capsys.readouterr()
            assert "REFUSED:" in output.out + output.err
            assert not any(line.startswith("zone-clean: held by ") for line in output.out.splitlines())
            assert files.read_text(folder / "__pycache__" / "x") == "keep"
    finally:
        files.unlock(holder)


@pytest.mark.parametrize("manifest, expected", [
    pytest.param("[land]\nlock_wait_deadline_s = 7\n", 7, id="set"),
    pytest.param(None, 1800, id="unset"),
])
def test_clean_tree_wait_bound(zone_ports, tmp_path, monkeypatch, manifest, expected):
    files = zone_ports.files
    root = tmp_path / "root"
    lock_path = tmp_path / "state/zit.lock"
    files.ensure_folder(root)
    files.ensure_folder(lock_path.parent)
    zone_ports.git.init(str(root))
    zone_ports.cwd = root
    zone_ports.zit_lock = lambda resolved: ("z", lock_path)
    if manifest is not None:
        path = tmp_path / "team.toml"
        files.write_text(path, manifest)
        zone_ports.env[env_name("CODETEAM_MANIFEST")] = str(path)
    calls = []
    lock = files.lock

    def observe(path, **kwargs):
        if path == lock_path:
            calls.append(kwargs.get("timeout"))
        return lock(path, **kwargs)

    monkeypatch.setattr(files, "lock", observe)
    assert clean_tree(str(root), lambda f, folders: {}, ports=zone_ports) == 0
    assert calls == [expected]


@pytest.mark.parametrize("case,command", [
    pytest.param("free", "codeteam-land zit z", id="lock-free"),
    pytest.param("held", "codeteam-land zit z", id="held-waits-bound"),
    pytest.param("no-wait", "codeteam-land zit z", id="held-no-wait"),
    pytest.param("no-wait", "a\r\nb\n", id="held-command-newlines"),
    pytest.param("lock-error", "codeteam-land zit z", id="lock-error"),
    pytest.param("no-zone", "codeteam-land zit z", id="no-zone-no-lock"),
])
def test_clean_tree_zit_lock(zone_ports, tmp_path, capsys, monkeypatch, case, command):
    files = zone_ports.files
    root = tmp_path / "root"
    output = root / "pkg/__pycache__"
    lock_path = tmp_path / "state/codeteam-zit-zone%2Fz.lock"
    files.ensure_folder(output)
    files.write_text(output / "x", "abc")
    files.ensure_folder(lock_path.parent)
    zone_ports.git.init(str(root))
    zone_ports.cwd = root
    zone_ports.zit_lock = lambda resolved: None if case == "no-zone" else ("z", lock_path)
    holder = None
    if case != "free":
        holder = files.lock(lock_path, timeout=0)
        assert holder is not None
        files.write_locked(holder, json.dumps({"pid": 4321, "command": command, "since": "2026-01-01T00:00:00Z"}))
    observed_lock = []
    walk, remove_tree = files.walk, files.remove_tree

    def probe_lock(operation):
        if case == "free":
            probe = files.lock(lock_path, timeout=0)
            observed_lock.append((operation, probe is None))
            if probe is not None:
                files.unlock(probe)

    def walk_with_probe(path):
        probe_lock("walk")
        yield from walk(path)

    def remove_with_probe(path):
        probe_lock("remove")
        remove_tree(path)

    monkeypatch.setattr(files, "walk", walk_with_probe)
    monkeypatch.setattr(files, "remove_tree", remove_with_probe)
    if case == "lock-error":
        lock = files.lock
        lock_error = FileError(errno.EACCES, "Permission denied", str(lock_path))

        def lock_or_fail(path, **kwargs):
            if path == lock_path:
                raise lock_error
            return lock(path, **kwargs)

        monkeypatch.setattr(files, "lock", lock_or_fail)
    start = zone_ports.clock.monotonic()
    try:
        if case == "no-wait":
            result = cmd_clean(["--no-wait", str(root)], ports=zone_ports)
        else:
            result = clean_tree(str(root), lambda f, folders: {str(folder): 3 for folder in folders}, ports=zone_ports)
        captured = capsys.readouterr()
        assert zone_ports.clock.monotonic() - start == (1800.0 if case == "held" else 0)
        fault_path = fault_log_path(zone_ports.home)
        fault_lines = files.read_text(fault_path).splitlines() if files.exists(fault_path) else []
        if case in ("held", "no-wait"):
            assert result == 2
            expected = "a b" if command == "a\r\nb\n" else "codeteam-land zit z"
            assert captured.out.splitlines() == [f"zone-clean: held by pid 4321 ({expected})"]
            assert "REFUSED:" not in captured.err
            assert files.exists(output / "x")
            if case == "no-wait":
                assert not fault_lines
            else:
                assert len(fault_lines) == 1
                fault = parse_fault_line(fault_lines[0])
                assert fault is not None
                assert fault.tool == "zone-tool"
                assert fault.reason == "lock-wait"
                assert fault.folder == f"{lock_path} pid 4321"
                assert fault.minutes_lost == 30.0
        elif case == "lock-error":
            assert not fault_lines
            assert result == 2
            assert (f"zone-clean: REFUSED: could not take the ZIT lock of zone z: {lock_error}; nothing removed"
                    in captured.err.splitlines())
            assert not any(line.startswith("zone-clean: held by ") for line in captured.out.splitlines())
            assert "Traceback" not in captured.err
            assert files.exists(output / "x")
        else:
            assert not fault_lines
            assert result == 0
            assert "zone-clean: removed pkg/__pycache__ (3 bytes)" in captured.out.splitlines()
            assert "zone-clean: freed 3 bytes" in captured.out.splitlines()
            assert not files.exists(output)
            if case == "free":
                assert {operation for operation, _ in observed_lock} == {"walk", "remove"}
                assert all(locked for _, locked in observed_lock)
                probe = files.lock(lock_path, timeout=0)
                assert probe is not None
                files.unlock(probe)
    finally:
        if holder is not None:
            files.unlock(holder)
