# codechi:test zut
from pathlib import Path

import pytest

from dan.adapters.wuji import Wuji
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.errors import JjError
from dan.model.process import Result
from dan.program.wujiflow import workflow


@pytest.mark.parametrize(
    "case, duration, expected_exists, expected_stderr",
    [
        ("answered", 0, False, "removed stale {lock}: 0 bytes and no process holds it"),
        ("unanswered", 60, True, "left {lock}: could not check whether a process holds it ("),
    ],
)
def test_command_bounds_stale_lock_check(case, duration, expected_exists, expected_stderr, capsys):
    clock = FakeClock()
    folder = Path("/request")
    gitdir = Path("/gitdir")
    lock = gitdir / "index.lock"
    files = FakeFiles(folder, gitdir, clock=clock)
    files.write_text(folder / ".git", f"gitdir: {gitdir}\n")
    files.write_text(gitdir / "HEAD", "ref: refs/heads/req/a/r1\n")
    files.write_text(lock, "")
    proc = FakeProc(clock)
    proc.programs["/usr/sbin/lsof"] = lambda call: (duration, Result(0, b"p1\ni999\n"))
    proc.programs["/fake/ccwuji"] = lambda call: (0, Result(0, b'{"ok":true}'))
    wuji = Wuji(proc, files, clock, binary="/fake/ccwuji", env={}, history=True)

    assert wuji.command(["status"], folder) == {"ok": True}
    assert files.exists(lock) is expected_exists
    output = capsys.readouterr().err.splitlines()
    assert len(output) == 1
    assert output[0] == expected_stderr.format(lock=lock) if case == "answered" else output[0].startswith(expected_stderr.format(lock=lock))


@pytest.mark.parametrize(
    "output, expected",
    [
        pytest.param(b'{"ok":true}', None, id="records-absent"),
        pytest.param(b'{"ok":true,"records":["approval"]}', None, id="record-not-dict"),
        pytest.param(b'{"ok":true,"records":[{"name":3}]}', None, id="name-not-string"),
        pytest.param(
            b'{"ok":true,"records":[{"name":"g7-passed"},{"name":"approval"}],"needs":["other"]}',
            frozenset({"g7-passed", "approval"}),
            id="recorded-names",
        ),
    ],
)
def test_evidence_names(output, expected):
    clock = FakeClock()
    folder = Path("/request")
    gitdir = Path("/gitdir")
    lock = gitdir / "index.lock"
    files = FakeFiles(folder, gitdir, clock=clock)
    files.write_text(folder / ".git", f"gitdir: {gitdir}\n")
    files.write_text(gitdir / "HEAD", "ref: refs/heads/req/a/r1\n")
    files.write_text(lock, "")
    proc = FakeProc(clock)
    proc.programs["/usr/sbin/lsof"] = lambda call: (0, Result(0, b"p1\ni999\n"))
    proc.programs["/fake/ccwuji"] = lambda call: (0, Result(0, output))
    wuji = Wuji(proc, files, clock, binary="/fake/ccwuji", env={}, history=True)

    if expected is None:
        with pytest.raises(JjError):
            wuji.evidence_names(folder, "squash-commit")
    else:
        assert wuji.evidence_names(folder, "squash-commit") == expected
    assert files.exists(lock)
    assert [process.invocation.argv[:4] for process in proc.processes.values()] == [
        ("/fake/ccwuji", "evidence", "list", "squash-commit")
    ]


@pytest.mark.parametrize(
    "checked, output, expected",
    [
        pytest.param(True, b'{"ok":true,"lines":"x"}', None, id="workflow-lines-string"),
        pytest.param(True, b'{"ok":true,"lines":[3]}', None, id="workflow-lines-item"),
        pytest.param(True, b'{"ok":true,"outcome":3}', None, id="workflow-outcome"),
        pytest.param(False, b'{"ok":true,"lines":"x"}', {"ok": True, "lines": "x"}, id="codeteam-lines-string"),
        pytest.param(False, b'{"ok":true,"lines":[3]}', {"ok": True, "lines": [3]}, id="codeteam-lines-item"),
        pytest.param(False, b'{"ok":true,"outcome":3}', {"ok": True, "outcome": 3}, id="codeteam-outcome"),
    ],
)
def test_workflow_wuji_answer_checks(checked, output, expected):
    clock = FakeClock()
    folder = Path("/request")
    files = FakeFiles(folder, clock=clock)
    proc = FakeProc(clock)
    proc.programs["/fake/ccwuji"] = lambda call: (0, Result(0, output))
    flow = workflow(proc=proc, files=files, clock=clock, binary="/fake/ccwuji", codeteam_home=Path("/home"))

    if checked:
        with pytest.raises(JjError, match="exited") as error:
            flow.wuji.command(["status"], folder)
        assert error.value.answer is None
    else:
        assert flow.codeteam_ccwuji(["status"], folder) == expected
