import json
import os

import pytest

from rr import ptyrefused, results
from rr.timecap import CapResult


# Recorded 2026-11-08 on this Mac (sandbox-exec denying the next free /dev/ttysNNN): the product's test watcher
# (scripts/moot-test-idle-watch.py) under Homebrew Python 3.15, verbatim.
WATCH_315 = '''Traceback (most recent call last):
  File "/private/tmp/pty-refused-scratch/watch.py", line 1053, in <module>
    sys.exit(main(sys.argv[1:]))
             ~~~~^^^^^^^^^^^^^^
  File "/private/tmp/pty-refused-scratch/watch.py", line 885, in main
    out_master, out_slave = open_terminal()
                            ~~~~~~~~~~~~~^^
  File "/private/tmp/pty-refused-scratch/watch.py", line 695, in open_terminal
    master, slave = pty.openpty()
                    ~~~~~~~~~~~^^
  File "/opt/homebrew/Cellar/python@3.15/3.15.0_1/Frameworks/Python.framework/Versions/3.15/lib/python3.15/pty.py", line 34, in openpty
    master_fd, slave_name = _open_terminal()
                            ~~~~~~~~~~~~~~^^
  File "/opt/homebrew/Cellar/python@3.15/3.15.0_1/Frameworks/Python.framework/Versions/3.15/lib/python3.15/pty.py", line 58, in _open_terminal
    raise OSError('out of pty devices')
OSError: out of pty devices'''

# Recorded the same day: pty.openpty() under /usr/bin/python3 (3.9), verbatim (no caret lines in 3.9).
WATCH_39 = '''Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/Applications/Xcode-beta.app/Contents/Developer/Library/Frameworks/Python3.framework/Versions/3.9/lib/python3.9/pty.py", line 30, in openpty
    master_fd, slave_name = _open_terminal()
  File "/Applications/Xcode-beta.app/Contents/Developer/Library/Frameworks/Python3.framework/Versions/3.9/lib/python3.9/pty.py", line 60, in _open_terminal
    raise OSError('out of pty devices')
OSError: out of pty devices'''

# Recorded the same day: os.openpty() called directly under Python 3.15, verbatim.
DIRECT_OPENPTY = '''Traceback (most recent call last):
  File "<string>", line 1, in <module>
    import os; print(os.openpty())
                     ~~~~~~~~~~^^
PermissionError: [Errno 1] Operation not permitted'''


def stream_line(event):
    return json.dumps(event).encode("utf-8") + b"\n"


def tool_event(content):
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_x", "content": content, "is_error": True}
    ]}}


@pytest.mark.parametrize(("text", "expected"), [
    (WATCH_315, 'OSError: out of pty devices (File "/opt/homebrew/Cellar/python@3.15/3.15.0_1/Frameworks/Python.framework/'
                'Versions/3.15/lib/python3.15/pty.py", line 58, in _open_terminal)'),
    (WATCH_39, 'OSError: out of pty devices (File "/Applications/Xcode-beta.app/Contents/Developer/Library/Frameworks/'
                'Python3.framework/Versions/3.9/lib/python3.9/pty.py", line 60, in _open_terminal)'),
    (DIRECT_OPENPTY, 'PermissionError: [Errno 1] Operation not permitted (import os; print(os.openpty()))'),
], ids=["watch-315", "watch-39", "direct-os-openpty"])
def test_recorded_traceback_evidence(text, expected):
    assert ptyrefused.find_in_text(text) == [expected]


@pytest.mark.parametrize("text", [
    "cat: x: Operation not permitted",
    'Traceback (most recent call last):\n  File "x.py", line 1, in <module>\n    open("x")\nPermissionError: [Errno 1] Operation not permitted',
    "OSError: out of pty devices",
    '  File "/lib/pty.py", line 34, in openpty\n' + "other\n" * 6 + "OSError: out of pty devices",
    '  File "/lib/notpty.py", line 34, in unrelated\nOSError: out of pty devices',
], ids=["bare-denial", "permission-no-openpty", "oserror-no-frame", "frame-too-far", "wrong-frame"])
def test_unanchored_or_unrelated_denials_are_not_evidence(text):
    assert ptyrefused.find_in_text(text) == []


def test_frame_exactly_six_lines_before_exception_matches():
    text = '  File "/lib/pty.py", line 34, in openpty\n' + "other\n" * 5 + "OSError: out of pty devices"
    assert ptyrefused.find_in_text(text) == [
        'OSError: out of pty devices (File "/lib/pty.py", line 34, in openpty)'
    ]


def test_nearest_qualifying_source_is_used():
    text = '  first.openpty()\n  second.openpty()\nPermissionError: [Errno 1] Operation not permitted: more'
    assert ptyrefused.find_in_text(text) == [
        'PermissionError: [Errno 1] Operation not permitted: more (second.openpty())'
    ]


@pytest.mark.parametrize("event", [
    {"type": "assistant", "message": {"content": [{"type": "text", "text": WATCH_315}]}},
    {"type": "result", "result": WATCH_315},
    {"type": "user", "message": {"role": "user", "content": []}, "toolUseResult": WATCH_315},
], ids=["assistant", "result", "tool-use-result-field"])
def test_non_tool_output_is_not_evidence(event):
    assert ptyrefused.find_in_stream(stream_line(event)) == []


def test_tool_result_string_contributes_evidence():
    assert ptyrefused.find_in_stream(stream_line(tool_event(WATCH_315))) == ptyrefused.find_in_text(WATCH_315)


def test_tool_result_text_blocks_join_before_classification():
    content = [{"type": "text", "text": '  File "/lib/pty.py", line 34, in openpty'},
               {"type": "image", "text": "ignored"},
               {"type": "text", "text": "OSError: out of pty devices"}]
    assert ptyrefused.find_in_stream(stream_line(tool_event(content))) == [
        'OSError: out of pty devices (File "/lib/pty.py", line 34, in openpty)'
    ]


def test_bad_lines_are_skipped_before_later_good_tool_result():
    data = b'not json\n\xff\xfe\n[]\n{"type":"user","message":{"content":"wrong"}}\n'
    data += stream_line(tool_event(DIRECT_OPENPTY))
    assert ptyrefused.find_in_stream(data) == ptyrefused.find_in_text(DIRECT_OPENPTY)


def test_duplicate_evidence_is_collapsed_in_first_occurrence_order():
    data = b"".join(stream_line(tool_event(text)) for text in [WATCH_315, DIRECT_OPENPTY, WATCH_315, DIRECT_OPENPTY])
    assert ptyrefused.find_in_stream(data) == ptyrefused.find_in_text(WATCH_315) + ptyrefused.find_in_text(DIRECT_OPENPTY)


def test_stream_evidence_is_limited_to_first_five_unique_hits():
    texts = [f'  File "/lib/pty.py", line {n}, in openpty\nOSError: out of pty devices' for n in range(7)]
    data = b"".join(stream_line(tool_event(text)) for text in [texts[0], *texts])
    assert ptyrefused.find_in_stream(data) == [ptyrefused.find_in_text(text)[0] for text in texts[:5]]


def test_public_status_and_exit_constants():
    assert ptyrefused.PTY_REFUSED == "pty-refused"
    assert ptyrefused.PTY_UNCHECKED == "pty-unchecked"
    assert ptyrefused.EXIT_PTY_REFUSED == 6


@pytest.mark.parametrize("cap_status", ["normal", "error", "timeout"])
def test_evidence_overrides_any_cap_status(cap_status):
    assert ptyrefused.outcome(cap_status, ["evidence"]) == "pty-refused"


@pytest.mark.parametrize("cap_status", ["normal", "error", "timeout"])
def test_no_evidence_preserves_cap_status(cap_status):
    assert ptyrefused.outcome(cap_status, []) == cap_status


@pytest.mark.parametrize("cap_status", ["normal", "error", "timeout"])
def test_result_record_with_evidence_contains_exact_fields(cap_status):
    res = CapResult(cap_status, 17, 2.5)
    evidence = ptyrefused.find_in_text(WATCH_315)
    assert ptyrefused.result_record(res, stream_line(tool_event(WATCH_315)), fingerprint="fp", case="case-a", effort_label="high") == {
        "status": "pty-refused", "cap_status": cap_status, "returncode": 17, "elapsed_s": 2.5,
        "fingerprint": "fp", "case": "case-a", "effort_label": "high", "pty_refused": evidence,
    }


@pytest.mark.parametrize("cap_status", ["normal", "error", "timeout"])
def test_result_record_without_evidence_preserves_cap_status(cap_status):
    res = CapResult(cap_status, 3, 0.5)
    assert ptyrefused.result_record(res, b"", fingerprint="fp", case="case-a", effort_label="low") == {
        "status": cap_status, "cap_status": cap_status, "returncode": 3, "elapsed_s": 0.5,
        "fingerprint": "fp", "case": "case-a", "effort_label": "low", "pty_refused": [],
    }


@pytest.mark.parametrize("cap_status", ["normal", "error", "timeout"])
def test_result_record_unreadable_stream_fails_closed(cap_status):
    res = CapResult(cap_status, 3, 0.5)
    assert ptyrefused.result_record(res, None, fingerprint="fp", case="case-a", effort_label="low") == {
        "status": "pty-unchecked", "cap_status": cap_status, "returncode": 3, "elapsed_s": 0.5,
        "fingerprint": "fp", "case": "case-a", "effort_label": "low", "pty_refused": None,
    }


@pytest.fixture
def result_dir(tmp_path):
    fd = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield tmp_path, fd
    finally:
        os.close(fd)


def test_read_file_returns_all_bytes(result_dir):
    path, fd = result_dir
    data = b"\x00stream\xff\n" * 20000
    (path / "stream.jsonl").write_bytes(data)
    assert results.read_file(fd, "stream.jsonl") == data


def test_read_file_refuses_symlink(result_dir):
    path, fd = result_dir
    (path / "target").write_bytes(b"secret")
    (path / "link").symlink_to(path / "target")
    with pytest.raises(results.ResultsError):
        results.read_file(fd, "link")


@pytest.mark.parametrize("name", ["", ".", "..", "../target", "nested/file"])
def test_read_file_refuses_bad_name(result_dir, name):
    _, fd = result_dir
    with pytest.raises(results.ResultsError):
        results.read_file(fd, name)


def test_read_file_wraps_missing_file_error(result_dir):
    _, fd = result_dir
    with pytest.raises(results.ResultsError):
        results.read_file(fd, "missing")


import run


@pytest.fixture
def live_run(tmp_path, monkeypatch):
    command_path = tmp_path / "command.json"
    command_path.write_text('{"command": "recorded"}\n')
    results_dir = tmp_path / "results" / "rr-x"
    monkeypatch.setattr(run.S, "auth_env", lambda: {})

    def launch(stream, status="normal", rc=0):
        def capped(argv, cap_s, *, cwd, env, stdout, stderr):
            os.write(stdout, stream)
            return CapResult(status, rc, 1.0)

        monkeypatch.setattr(run, "run_capped", capped)
        rep = run.Report()
        exit_code = run._live_run(["recorded-command"], 10, cwd=tmp_path, env={}, results_dir=results_dir,
                                  command_path=command_path, fingerprint="fp", case="cr-x", effort_label="xhigh",
                                  rep=rep)
        record = json.loads((results_dir / "result.json").read_text())
        return exit_code, record, rep, results_dir, command_path

    return launch


def test_live_run_reports_pty_refusal_and_copies_command(live_run):
    exit_code, record, rep, results_dir, command_path = live_run(stream_line(tool_event(WATCH_315)))
    evidence = ptyrefused.find_in_text(WATCH_315)
    assert exit_code == ptyrefused.EXIT_PTY_REFUSED == 6
    assert record["status"] == "pty-refused"
    assert record["cap_status"] == "normal"
    assert record["pty_refused"] == evidence
    assert any("not scored. Re-run the case" in line for line in rep.lines)
    assert all(item in rep.lines for item in evidence)
    assert (results_dir / "command.json").read_bytes() == command_path.read_bytes()


def test_live_run_reports_normal_without_evidence(live_run):
    exit_code, record, rep, _, _ = live_run(stream_line(tool_event("ordinary output")))
    assert exit_code == 0
    assert record["status"] == "normal"
    assert record["pty_refused"] == []
    assert any("Status normal" in line for line in rep.lines)


def test_live_run_reports_error_without_evidence(live_run):
    exit_code, record, rep, _, _ = live_run(stream_line(tool_event("ordinary output")), "error", 1)
    assert exit_code == 5
    assert record["status"] == "error"
    assert record["pty_refused"] == []
    assert any("Status error" in line for line in rep.lines)


def test_live_run_reports_unchecked_when_stream_read_fails(live_run, monkeypatch):
    def fail_read(dir_fd, name):
        raise results.ResultsError("stream unavailable")

    monkeypatch.setattr(run.R, "read_file", fail_read)
    exit_code, record, rep, _, _ = live_run(stream_line(tool_event("ordinary output")))
    assert exit_code == 5
    assert record["status"] == "pty-unchecked"
    assert record["pty_refused"] is None
    assert any("stream could not be read back" in line for line in rep.lines)
