# codechi:test zit
"""Request widening treats lock failures as advisory."""
import json

import pytest
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from dan.zone.widen_request import widen_request


@pytest.mark.parametrize("outcome, tail", [
    pytest.param(ProcessError("cannot start child"), "cannot start child", id="os-error"),
    pytest.param(Result(7),
                 "exit 7 (the widen's stderr is above)", id="exit-7"),
    pytest.param(Result(3),
                 "exit 3 (the widen's stderr is above)", id="exit-3"),
])
def test_failure_prints_one_stderr_line_without_raising(capsys, request_tree, zone_ports, outcome, tail, observe_land):
    root, manifest = request_tree
    calls = observe_land(zone_ports, root, manifest, result=outcome)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == ["check", "widen"]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"zone-tool: request folder not widened: {tail}\n"
    lock = zone_ports.root / "gitdirs/request-42/codeteam-widen.json.lock"
    assert zone_ports.files.exists(lock)
    token = zone_ports.files.lock(lock, timeout=0)
    assert token is not None
    zone_ports.files.unlock(token)


@pytest.mark.parametrize("case,expected", [
    ("matching", 0),
    ("contended", 0),
    ("own-file", 1),
    ("manifest", 1),
    ("commit", 1),
])
def test_widen_once(request_tree, zone_ports, case, expected, observe_land):
    root, manifest = request_tree
    git, repo = zone_ports.git, str(root)
    tree = git.working(repo).files
    tree["pkg/a.py"] = b"value = 1\n"
    git.stage(repo)
    base = git.commit(repo, "initial")
    zone_ports.files.write_atomic(zone_ports.root / "team/land/wo/request-42.json", json.dumps({"base": base}))
    calls = observe_land(zone_ports, root, manifest)
    if case == "commit":
        tree["pkg/a.py"] = b"value = 2\n"
    widen_request(root, zone_ports.env, ports=zone_ports)
    assert calls == ["check", "widen"]
    if case == "own-file":
        tree["pkg/new.py"] = b"new = True\n"
    elif case == "manifest":
        zone_ports.files.append(manifest, "# changed\n")
    elif case == "commit":
        git.stage(repo)
        git.commit(repo, "edit a")
    if case == "contended":
        files = zone_ports.files
        record = zone_ports.root / "gitdirs/request-42/codeteam-widen.json"
        current = {"own_files": [], "manifest": "35b2bb842e57be7c65ec27af28397957140e2f6730230375a72bd615bf474f0a",
                   "commit": base}
        files.remove(record)
        holder = files.lock(record.with_name(record.name + ".lock"))
        assert holder is not None

        def finish_holder():
            files.write_text(record, json.dumps(current))
            files.unlock(holder)

        zone_ports.clock.call_later(0.05, finish_holder)
    calls.clear()
    widen_request(root, zone_ports.env, ports=zone_ports)
    assert calls.count("widen") == expected
    if case in ("matching", "contended"):
        assert calls == []
    if case == "contended":
        assert json.loads(files.read_text(record)) == current
        assert not files.exists(fault_log_path(zone_ports.home))


def test_widen_request_lock_deadline(capsys, request_tree, zone_ports, observe_land, lock_deadline):
    root, manifest = request_tree
    git, repo = zone_ports.git, str(root)
    git.working(repo).files["pkg/a.py"] = b"value = 1\n"
    git.stage(repo)
    base = git.commit(repo, "initial")
    zone_ports.files.write_atomic(zone_ports.root / "team/land/wo/request-42.json", json.dumps({"base": base}))
    lock_deadline("dan.zone.widen_request")
    calls = observe_land(zone_ports, root, manifest)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == ["check", "widen"]
    assert not zone_ports.files.exists(zone_ports.root / "gitdirs/request-42/codeteam-widen.json")
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert "Lock still held" in lines[0] and "widen record not written" in lines[0]
    assert "request folder not widened" not in lines[0]
    assert not zone_ports.files.exists(fault_log_path(zone_ports.home))


def test_lock_unavailable_widens_without_lock(capsys, request_tree, zone_ports, tmp_path, observe_land):
    root, manifest = request_tree
    gitdir = tmp_path / "gitdirs/request-42"
    lock = tmp_path / "team/wo/z/request-42/../../../../gitdirs/request-42/codeteam-widen.json.lock"
    zone_ports.files.read_only.add(gitdir)
    calls = observe_land(zone_ports, root, manifest)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == ["check", "widen"]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("zone-tool: request folder not widened: ")
    assert str(lock) in captured.err
    assert captured.err.endswith("\n")
    assert captured.err.count("\n") == 1
