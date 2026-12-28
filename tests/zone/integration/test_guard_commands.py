# codechi:test zit
"""Whole-run budgets, check scope and retry rules with an in-memory request folder."""
import fnmatch
import json
from pathlib import Path

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.testing.zone import fake_tree
from dan.zone._key_groups import _key_groups
from dan.zone._key_parts import _key_parts
from dan.zone.cmd_check import cmd_check
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_grant import cmd_grant
from dan.zone.cmd_test_run import cmd_test
from dan.zone.guard_file import GUARD_FILE
from dan.zone.guard_run import guard_run
from dan.zone.guards_write_back import guards_write_back
from dan.zone.record_hit import record_hit
from dan.zone.record_path import record_path


@pytest.fixture
def request_ports(zone_ports, tmp_path):
    p = zone_ports
    p.env = {}
    p.cwd = tmp_path / "requests/agent-1"
    p.files.ensure_folder(p.cwd / ".git")
    p.git.init(str(p.cwd))
    data = {"pk/A/a.rs": "a", "pkg/test_x.py": "test", "a/ok.py": "x = 1", "b/bad.py": "def broken(:", "c/ok.py": "x = 2"}
    fake_tree(p.files, p.cwd, data)
    p.git.working(str(p.cwd)).files.update({path: text.encode() for path, text in data.items()})
    p.git.stage(str(p.cwd))
    p.git.commit(str(p.cwd), "init")
    return p


def save(p, key, result, time, **more):
    p.files.write_atomic(record_path(p.cwd, key), json.dumps(dict(key=key, result=result, time=time, **more)))


def test_guards_write_back_lock_deadline(checkout, capsys, lock_deadline):
    ports, root = checkout.ports, checkout.root
    guard = root / ".git" / GUARD_FILE
    guards_write_back(root, {"checks": {"first": "PASS"}}, ports=ports)
    before = ports.files.read_bytes(guard)
    changed = json.loads(before)
    changed["checks"]["waited"] = "PASS"
    lock_deadline("dan.zone.guards_lock")
    guards_write_back(root, changed, ports=ports)
    assert ports.files.read_bytes(guard) == before
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("zone-tool: ") and "Lock still held" in lines[0]
    assert not ports.files.exists(fault_log_path(ports.files.expanduser("~")))


def test_grant_lock_deadline(request_ports, capsys, lock_deadline):
    p = request_ports
    root = p.cwd
    p.env["ZONE_CHECK"] = "0"
    guard_run(root, "one pk/A", "clean", False, ports=p)
    guard = root / ".git" / GUARD_FILE
    before = p.files.read_bytes(guard)
    capsys.readouterr()
    lock_deadline("dan.zone.guards_lock")
    code = cmd_grant([str(root), "pk/A", "--reason", "review round"], ports=p)
    output = capsys.readouterr()
    assert code == 7
    assert output.out == ""
    assert any("no grant recorded" in line and "deadline" in line for line in output.err.splitlines())
    assert p.files.read_bytes(guard) == before


@pytest.mark.parametrize("landing", [False, True])
def test_guards(request_ports, landing, capsys):
    p = request_ports
    root = p.cwd
    if landing:
        p.env.update({env_name("CODETEAM_LANDING"): "1", "ZONE_CHECK": "0"})
        assert guard_run(root, "one pk/A", "broken", False, ports=p) is None
        p.env.clear()

    def make(call):
        if "-n" in call.argv:
            return 0, Result(0, b"test ! -f BROKEN")
        if p.files.exists(root / "BROKEN"):
            return 0, Result(1, b"error[E0425]: cannot find value")
        return 0, Result(0)

    p.proc.programs["make"] = make

    def guard(key="one pk/A", joined=False):
        tree = "broken" if p.files.exists(root / "BROKEN") else "clean"
        return guard_run(root, key, tree, joined, ports=p)

    assert guard() is None
    p.files.write_atomic(root / "BROKEN", "x")
    refusal = guard()
    assert "REFUSED" in refusal and "E0425" in refusal
    assert "REFUSED" in guard("one pk/A --filter X")
    assert guard(joined=True) is None
    p.files.remove(root / "BROKEN")
    save(p, "one pk/A", "FAIL", "2026-11-06T10:00:00-06:00", tail=["FAIL pk/A/a.rs (exit 1)"])
    assert "FAILED" in guard()
    assert guard("one pk/A --filter X") is None
    save(p, "one pk/A --filter X", "PASS", "2026-11-06T10:05:00-06:00")
    assert guard() is None
    save(p, "one pk/A", "PASS", "2026-11-06T10:10:00-06:00")
    for _ in range(2):
        assert guard() is None
    refusal = guard()
    assert "used its 4 whole runs" in refusal and f"zone-tool grant {root} pk/A --reason" in refusal
    assert guard("one pk/A --filter Y") is None
    cmd_grant([str(root), "one", "pk/A", "--reason", "review round 3"], ports=p)
    assert guard() is None
    assert "REFUSED" in guard()
    cmd_grant([str(root), "pk/A", "--reason", "review round 4"], ports=p)
    assert guard() is None
    for directory, listed in [("pk/Z", ["counted whole-run keys:", "  pk/A"]), ("pk/A", ["  one pk/A", "  one pk/A owns=a"])]:
        if directory == "pk/A":
            guard("one pk/A owns=a")
        state = root / ".git" / GUARD_FILE
        before = p.files.read_bytes(state)
        with pytest.raises(SystemExit) as exc:
            cmd_grant([str(root), directory, "--reason", "x"], ports=p)
        assert exc.value.code == 2 and p.files.read_bytes(state) == before
        errors = capsys.readouterr().err.splitlines()
        assert all(line in errors for line in listed)
    p.env["ZONE_CHECK"] = "0"
    p.files.write_atomic(root / "BROKEN", "x")
    assert "type-check" not in (guard("one pk/B") or "")


def test_group_records(request_ports):
    p = request_ports
    root = p.cwd
    p.env["ZONE_CHECK"] = "0"
    unit, integration = "one pkg owns=", "one pkg owns= test-group=integration"
    assert record_path(root, unit) != record_path(root, integration)
    save(p, unit, "PASS", "2026-01-01T00:00:00", hash=record_hit(root, unit, "", None, ports=p)[2], salt="")
    assert record_hit(root, unit, "", None, ports=p)[0] is not None
    assert record_hit(root, integration, "", None, ports=p)[0] is None
    assert _key_parts(integration) == ("one", "pkg", [])
    assert _key_parts("one pkg --filter x test-group=integration")[2] == ["--filter", "x"]
    assert _key_groups("one pkg owns= group=integration test-group=integration") == ("group=integration", "test-group=integration")
    assert _key_groups(unit) == ()
    save(p, unit, "FAIL", "2026-01-01T00:00:00", tail=["pkg/test_x.py"])
    for narrow, unlocks in [("one pkg/test_x.py owns= test-group=integration", False), ("one pkg/test_x.py owns=", True)]:
        save(p, narrow, "PASS", "2026-01-02T00:00:00", tail=[])
        refusal = guard_run(root, unit, "test-hash", False, ports=p)
        assert refusal is None if unlocks else "REFUSED" in refusal
        p.files.remove(record_path(root, narrow))
    manifest = root.parent / "ccjin.toml"
    p.files.write_atomic(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    p.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    save(p, "one pkg/test_x.py owns= test-group=integration", "PASS", "2026-01-02T00:00:00", tail=[])
    assert guard_run(root, unit, "test-hash", False, ports=p) is None


def test_group_env(request_ports):
    p = request_ports
    p.env.update({
        env_name("CODETEAM_TEST_GROUP"): "integration",
        env_name("CODETEAM_MANIFEST"): "secret",
        "HERDR_SESSION": "secret",
    })
    _, env = p.rules.child_command(p.env, "python3", "integration", False)
    assert env[env_name("CODETEAM_TEST_GROUP")] == "integration"
    assert env_name("CODETEAM_MANIFEST") not in env and "HERDR_SESSION" not in env


def test_corrected_command(request_ports, capsys):
    p = request_ports
    def echo(call):
        _, _, word, code = call.argv
        return 0, Result(int(code), (word + "\n").encode())

    p.proc.programs["sh"] = echo
    args = ["--cached", "--key", "one pkg/x.py test-group=validation", "--", "sh", "-c"]
    assert cmd_test([*args, "wrong-invocation", "1"], ports=p) == 1
    assert cmd_test([*args, "corrected-ran", "0"], ports=p) == 0
    assert "corrected-ran" in capsys.readouterr().out.splitlines()
    assert cmd_test([*args, "corrected-ran", "0"], ports=p) == 0
    lines = capsys.readouterr().out.splitlines()
    assert any("already recorded" in line for line in lines) and "corrected-ran" not in lines


def test_listing_does_not_answer_or_create_pass(request_ports, capsys):
    p = request_ports
    def echo(call):
        _, _, word, code = call.argv
        return 0, Result(int(code), (word + "\n").encode())

    p.proc.programs["sh"] = echo
    key = "one pkg/x.py test-group=validation"
    args = ["--cached", "--key", key, "--", "sh", "-c", "command-ran"]
    record = record_path(p.cwd, key)
    log = Path(p.git.git_dir(str(p.cwd))) / "zone-test-commits.jsonl"
    p.env["LIST"] = "1"
    assert cmd_test([*args, "0"], ports=p) == 0
    assert not p.files.exists(record)
    capsys.readouterr()
    p.env.pop("LIST")
    assert cmd_test([*args, "0"], ports=p) == 0
    output = capsys.readouterr().out
    assert "command-ran" in output.splitlines() and "already recorded" not in output
    before = p.files.read_bytes(record)
    assert json.loads(before)["result"] == "PASS"
    commits = p.files.read_text(log) if p.files.exists(log) else ""
    p.env["LIST"] = "1"
    for code in (0, 1):
        assert cmd_test([*args, str(code)], ports=p) == code
        assert p.files.read_bytes(record) == before
        assert (p.files.read_text(log) if p.files.exists(log) else "") == commits
        assert cmd_covered([], ports=p) == 0


def test_check_scopes(request_ports, capsys):
    p = request_ports
    root = p.cwd
    p.matches = lambda folder, glob: fnmatch.filter(p.files.list_folder(folder), glob)
    calls = []

    def check(call):
        _, _, text, _, *paths = call.argv
        calls.append(paths)
        if text.startswith("py"):
            for path in paths or ["."]:
                for name in p.git.files(str(root)):
                    if path != "." and not name.startswith(path + "/"):
                        continue
                    if name.endswith(".py"):
                        try:
                            compile(p.files.read_text(root / name), name, "exec")
                        except SyntaxError as error:
                            return 0, Result(1, stderr=error.filename.encode())
        return 0, Result(0)

    p.proc.programs["sh"] = check
    for owns, command, directory, clear, code, log in [
        ("", "py", "a", True, 0, ["a"]), ("", "py", "b", True, 1, ["b"]),
        ("", "py", "a", True, 0, ["a"]), ("", "py", "b", False, 1, ["b"]),
        ("", "py", "a", False, 0, None), ("a:c", "py", ".", True, 0, ["a", "c"]),
        ("a:c", "py", "./", False, 0, None), ("a:b", "py", ".", False, 1, ["a", "b"]),
        ("", "py", ".", False, 1, []), ("", "rec", "a", True, 0, ["a"]),
        ("a:c", "rec", ".", True, 0, ["a", "c"]), ("[ca]", "rec", ".", True, 0, ["a", "c"]),
        ("", "rec", ".", True, 0, []), ("nosuch", "rec", ".", True, 0, None),
    ]:
        calls.clear()
        if clear:
            p.files.remove(root / ".git" / GUARD_FILE, missing_ok=True)
        p.env.update({env_name("CODETEAM_OWNS"): owns, "ZONE_CHECK_CMD": command})
        assert cmd_check([directory], ports=p) == code
        assert calls == ([] if log is None else [log])
        output = capsys.readouterr().out
        if code:
            assert "b/bad.py" in output
    p.env = {"ZONE_CHECK_CMD": "py"}
    p.files.remove(root / ".git" / GUARD_FILE)
    assert guard_run(root, "one a", "hash", False, ports=p) is None
    reason = guard_run(root, "one b", "hash", False, ports=p)
    assert "REFUSED" in reason and "b/bad.py" in reason
