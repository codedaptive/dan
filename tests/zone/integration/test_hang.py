# codechi:test zit
"""An idle child is hung only when a whole window also passed without output."""
import json

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_test_run import cmd_test
from dan.zone.record_path import record_path


@pytest.fixture
def repo(zone_ports):
    zone_ports.env = {env_name("CODETEAM_HANG_WINDOW"): "2", env_name("CODETEAM_HANG_CPU_PCT"): "1"}
    return zone_ports


def record(repo):
    return json.loads(repo.files.read_text(record_path(repo.cwd, "hang-e2e")))


@pytest.mark.parametrize("diagnostic", [b"", b"No space left on device\n"], ids=["silent", "diagnostic"])
def test_a_silent_idle_child_is_hung_and_recorded(repo, capsys, diagnostic):
    repo.proc.programs["idle"] = lambda call: (300, Result(0, diagnostic))
    rc = cmd_test(["--key", "hang-e2e", "--", "idle"], ports=repo)
    assert rc == 124
    assert "zone-test: HUNG:" in capsys.readouterr().err
    rec = record(repo)
    assert (rec["result"], rec["exit"]) == ("HUNG", 124)
    assert rec["reason"].startswith("hung:")
    assert 2 <= repo.clock.monotonic() < 3
    assert not any(repo.proc.pid_alive(pid) for pid in repo.proc.processes)


def test_a_child_that_keeps_printing_runs_past_the_window_and_passes(repo, capsys):
    lines = b"".join(f"tick {i}\n".encode() for i in range(10))
    repo.proc.programs["ticks"] = lambda call: (5, Result(0, lines))
    repo.proc.line_interval["ticks"] = 0.5
    assert cmd_test(["--key", "hang-e2e", "--", "ticks"], ports=repo) == 0
    output = capsys.readouterr()
    assert "HUNG" not in output.err
    assert "tick 9" in output.out
    rec = record(repo)
    assert (rec["result"], rec["exit"], rec["reason"]) == ("PASS", 0, None)
    assert repo.clock.monotonic() == 5


def test_output_after_join(repo, capsys):
    repo.proc.programs["ticks"] = lambda call: (1, Result(0, b"early\nlate\n"))
    repo.proc.line_interval["ticks"] = 15
    joins = []
    pump = repo.proc.pump_lines

    def delayed(pid, receive):
        pump(pid, receive)
        def join(timeout):
            joins.append(timeout)
            repo.clock.sleep(timeout)
        return join

    repo.proc.pump_lines = delayed
    assert cmd_test(["--key", "hang-e2e", "--", "ticks"], ports=repo) == 0
    assert joins == [10]
    repo.clock.sleep(10)
    assert capsys.readouterr().out == "early\n"
    rec = record(repo)
    assert rec["tail"] == ["early"]
    assert repo.files.read_bytes(repo.cwd / rec["log"]) == b"early\n"


def test_record_newlines(repo, capsys):
    raw = b"test-one: run python -m pytest\rfirst\rsecond\r\n=== slowest durations ===\r1.10s call test_a.py::test_a\r\n1 passed\r"
    repo.proc.programs["mixed"] = lambda call: (0, Result(0, raw))
    assert cmd_test(["--key", "hang-e2e", "--", "mixed"], ports=repo) == 0
    rec = record(repo)
    assert rec["tail"] == ["test-one: run python -m pytest", "first", "second", "1 passed"]
    assert capsys.readouterr().out == "test-one: run python -m pytest\nfirst\nsecond\n1 passed\n"
    assert repo.files.read_bytes(repo.cwd / rec["log"]) == raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    assert rec["file_seconds"] == {"test_a.py": 1.1}
    assert rec["test_seconds"] == {"test_a.py::test_a": 1.1}


def test_run_record_in_place(repo):
    path = record_path(repo.cwd, "hang-e2e")
    repo.proc.programs["test"] = lambda call: (0, Result(0, b"1 passed\n"))
    repo.files.write_text(path, "{}")
    inode = repo.files.info(path).inode
    assert cmd_test(["--key", "hang-e2e", "--", "test"], ports=repo) == 0
    assert repo.files.info(path).inode == inode
    assert record(repo)["result"] == "PASS"
