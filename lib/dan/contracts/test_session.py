# codechi:test zit
"""The subprocess options used for team session commands."""

import signal

import pytest

from dan.model.process import Result


@pytest.mark.parametrize("tty, expected", [(False, False), (True, True)])
def test_is_terminal(terminal_input, tty, expected):
    assert terminal_input("", tty).is_terminal() is expected


def test_read_line(terminal_input):
    source = terminal_input("first\nsecond\r\n\nlast", False)
    assert [source.read_line() for _ in range(5)] == ["first", "second", "", "last", ""]


@pytest.mark.parametrize("text", [True, False])
def test_session_capture(command, text):
    args = [command.echo, "two words\r\nthree", "3"]
    r = command.run(args, cwd=command.folder, env={"KEY": "v"}, capture_output=True, text=text)
    expected = command.folder + "\nv\ntwo words\r\nthree\n"
    assert r.returncode == 3
    assert r.stdout == (expected.replace("\r\n", "\n") if text else expected.encode())
    assert r.stderr == ("diagnostic\n" if text else b"diagnostic\n")


def test_session_check(command):
    args = [command.echo, "text", "9"]
    with pytest.raises(command.failure) as failed:
        command.run(args, cwd=command.folder, env={"KEY": "v"}, capture_output=True, check=True, text=True)
    assert failed.value.returncode == 9
    assert failed.value.stderr == "diagnostic\n"
    assert failed.value.stdout == command.folder + "\nv\ntext\n"
    with pytest.raises(FileNotFoundError):
        command.run([command.folder + "/missing"])


def test_session_uncaptured(command):
    r = command.run([command.echo, "quiet", "9"], env={"KEY": "v"})
    assert (r.returncode, r.stdout, r.stderr) == (9, None, None)


def test_owned_spawn(owned):
    argv = ["/demo", "two words", "é", ""]
    owned.proc.programs[argv[0]] = lambda call: (0, Result(len(call.argv)))
    assert owned.spawn(argv, lambda pid: 10 + owned.proc.wait(pid)) == 14
    child, = owned.proc.processes.values()
    assert child.invocation.argv == tuple(argv)


def test_owned_missing(owned, capsys):
    assert owned.spawn(["/missing"], lambda pid: pytest.fail("waited for missing command")) == 127
    assert not owned.proc.processes
    assert capsys.readouterr().err.startswith("codeteam-own: /missing: ")


@pytest.mark.parametrize("owned", ["adapter"], indirect=True)
def test_owned_early_signal(owned):
    owned.early = signal.SIGTERM
    owned.proc.programs["/demo"] = lambda call: (0, Result(0))
    assert owned.spawn(["/demo"], owned.proc.wait) == 0
    pid, = owned.proc.processes
    assert owned.forwarded == [(pid, signal.SIGTERM)]


@pytest.mark.parametrize("owned", ["adapter"], indirect=True)
@pytest.mark.parametrize("sig", [signal.SIGINT, signal.SIGHUP, signal.SIGTERM])
def test_owned_running_signal(owned, sig):
    owned.proc.programs["/demo"] = lambda call: (1, Result(3))

    def wait(pid):
        owned.handlers[sig](sig, None)
        assert owned.forwarded == [(pid, sig)]
        return owned.proc.wait(pid)

    assert owned.spawn(["/demo"], wait) == 3
