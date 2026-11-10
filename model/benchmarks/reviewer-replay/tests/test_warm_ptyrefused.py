"""Warm preruns classify captured process output and refuse unsafe templates."""
import json
import os
import shlex
from pathlib import Path

import pytest

import run
from conftest import _integration_only
from rr import ptyrefused
from rr import setup as S
from rr import warm as W
from test_ptyrefused import DIRECT_OPENPTY, WATCH_39, WATCH_315
from test_warm import guard_template, mkroot, template


@pytest.mark.parametrize("traceback", [WATCH_315, WATCH_39, DIRECT_OPENPTY],
                         ids=["watch-315", "watch-39", "direct-openpty"])
def test_find_in_log_recorded_tracebacks_in_build_output(traceback):
    data = f"make test\ncompiling\n{traceback}\ntest failed\n".encode()
    assert ptyrefused.find_in_log(data) == ptyrefused.find_in_text(traceback)


def test_find_in_log_replaces_invalid_utf8_before_traceback():
    data = b"make: invalid bytes \xff\xfe\n" + WATCH_39.encode() + b"\nend\n"
    assert ptyrefused.find_in_log(data) == ptyrefused.find_in_text(WATCH_39)


def test_find_in_log_collapses_duplicates_in_first_seen_order():
    data = "\n".join([WATCH_315, DIRECT_OPENPTY, WATCH_315, DIRECT_OPENPTY]).encode()
    assert ptyrefused.find_in_log(data) == (
        ptyrefused.find_in_text(WATCH_315) + ptyrefused.find_in_text(DIRECT_OPENPTY))


def test_find_in_log_limits_distinct_evidence_to_first_five():
    texts = [f'  File "/lib/pty.py", line {n}, in openpty\nOSError: out of pty devices'
             for n in range(7)]
    data = "\n".join([texts[0], *texts]).encode()
    assert ptyrefused.find_in_log(data) == [ptyrefused.find_in_text(text)[0] for text in texts[:5]]


@pytest.mark.parametrize("text", ["OSError: out of pty devices", "Operation not permitted",
                                  "PermissionError: [Errno 1] Operation not permitted"])
def test_find_in_log_ignores_unanchored_denials(text):
    assert ptyrefused.find_in_log(text.encode()) == []


@pytest.fixture
def save_prerun(tmp_path):
    clone = tmp_path / "run" / "clone"
    clone.mkdir(parents=True)
    (clone / "source.txt").write_text("source\n")
    cargo = tmp_path / "run" / "cargo-home"
    cargo.mkdir()
    (cargo / "crate.txt").write_text("crate\n")
    dst = tmp_path / "template"
    meta = {"case": "fx-01", "head": "abc1234", "zone": "apps/x"}

    def save(output):
        command = f"printf '%s\\n' {shlex.quote(output)} >&2; echo 'prerun exit swift=1 rust=0'"
        return W.prerun_save(dst, ["/bin/sh", "-c", command], clone, cargo, dict(os.environ), 30, meta)

    return save, dst, meta


def assert_saved_status(dst, status, meta):
    assert json.loads((dst / "status.json").read_text()) == status
    assert set(status) == {"status", "cap_status", "returncode", "elapsed_s", "swift_rc", "rust_rc",
                           "pty_refused", *meta}
    assert {key: status[key] for key in meta} == meta
    assert status["returncode"] == 0
    assert isinstance(status["elapsed_s"], (int, float))
    assert (dst / "clone" / "source.txt").read_text() == "source\n"
    assert (dst / "cargo-home" / "crate.txt").read_text() == "crate\n"


@_integration_only
def test_prerun_save_marks_recorded_refusal_and_parses_exit_codes(save_prerun):
    save, dst, meta = save_prerun
    status = save(WATCH_315)
    assert status["status"] == "pty-refused"
    assert status["cap_status"] == "normal"
    assert status["pty_refused"] == ptyrefused.find_in_text(WATCH_315)
    assert status["pty_refused"] == ptyrefused.find_in_log((dst / "prerun.log").read_bytes())
    assert (status["swift_rc"], status["rust_rc"]) == (1, 0)
    assert_saved_status(dst, status, meta)


@_integration_only
def test_prerun_save_records_normal_without_refusal(save_prerun):
    save, dst, meta = save_prerun
    status = save("ordinary test output")
    assert status["status"] == "normal"
    assert status.get("cap_status") == "normal"
    assert status["pty_refused"] == []
    assert (status["swift_rc"], status["rust_rc"]) == (1, 0)
    assert_saved_status(dst, status, meta)


@_integration_only
def test_prerun_save_unreadable_log_fails_closed_and_keeps_template(save_prerun, monkeypatch):
    save, dst, meta = save_prerun
    read_bytes = Path.read_bytes

    def unreadable(path):
        if path == dst / "prerun.log":
            raise OSError("log unavailable")
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", unreadable)
    try:
        status = save(WATCH_315)
    except OSError as exc:
        pytest.fail(f"unreadable prerun log must not escape: {exc}")
    assert status["status"] == "pty-unchecked"
    assert status["cap_status"] == "normal"
    assert status["pty_refused"] is None
    assert status["swift_rc"] is None and status["rust_rc"] is None
    assert_saved_status(dst, status, meta)


@pytest.mark.parametrize("bad_status", ["pty-refused", "pty-unchecked"])
def test_restore_refuses_unsafe_status_before_copy(guard_template, tmp_path, monkeypatch, bad_status):
    tpl, head = guard_template
    status_path = tpl / "status.json"
    status = json.loads(status_path.read_text())
    status.update(status=bad_status, pty_refused=["recorded evidence"] if bad_status == "pty-refused" else None)
    status_path.write_text(json.dumps(status))
    root = tmp_path / "root"
    rid = mkroot(root)
    clone, cargo = root / "w" / "clone", root / "cargo-home"
    copied = []
    real_copy = W._copy

    def record_copy(src, dest):
        copied.append((src, dest))
        real_copy(src, dest)

    monkeypatch.setattr(W, "_copy", record_copy)
    with pytest.raises(S.SetupError) as exc:
        W.restore(tpl, clone, cargo, "fx-01", head, run_root=root, run_root_id=rid, survivor_writable=())
    assert bad_status in str(exc.value)
    assert "--prerun-save" in str(exc.value)
    assert copied == []
    assert not list(tmp_path.glob(".rr-restore-*"))
    assert not clone.exists() and not cargo.exists()


@_integration_only
def test_restore_accepts_legacy_normal_status_without_pty_keys(template, tmp_path):
    tpl, head = template
    root = tmp_path / "root"
    rid = mkroot(root)
    clone, cargo = root / "w" / "clone", root / "cargo-home"
    status = W.restore(tpl, clone, cargo, "fx-01", head, run_root=root, run_root_id=rid, survivor_writable=())
    assert status["status"] == "normal" and "pty_refused" not in status and "cap_status" not in status
    assert (clone / "a.txt").read_text() == "head\n"
    assert (cargo / "registry" / "x.txt").read_text() == "crate\n"


@pytest.fixture
def prerun_record():
    return {"status": "normal", "cap_status": "normal", "returncode": 0, "elapsed_s": 1.5,
            "swift_rc": 1, "rust_rc": 0, "pty_refused": [], "case": "fx-01", "head": "abc1234",
            "zone": "apps/x"}


def test_prerun_outcome_reports_refusal_and_evidence(prerun_record):
    evidence = ptyrefused.find_in_text(WATCH_315) + ptyrefused.find_in_text(DIRECT_OPENPTY)
    prerun_record.update(status="pty-refused", pty_refused=evidence)
    rep = run.Report()
    assert run._prerun_outcome(prerun_record, rep) == ptyrefused.EXIT_PTY_REFUSED == 6
    assert any("Prerun" in line and "pty-refused" in line for line in rep.lines)
    assert any("not the model's doing" in line.lower() for line in rep.lines)
    assert any("--prerun-save" in line for line in rep.lines)
    assert all(item in rep.lines for item in evidence)


def test_prerun_outcome_reports_unreadable_log(prerun_record):
    prerun_record.update(status="pty-unchecked", pty_refused=None, swift_rc=None, rust_rc=None)
    rep = run.Report()
    assert run._prerun_outcome(prerun_record, rep) == 5
    assert any("Prerun" in line and "pty-unchecked" in line for line in rep.lines)
    assert any("prerun.log could not be read back" in line for line in rep.lines)


@pytest.mark.parametrize("status", ["normal", "error", "timeout"])
def test_prerun_outcome_preserves_success_exit_for_other_statuses(prerun_record, status):
    prerun_record.update(status=status, cap_status=status)
    rep = run.Report()
    assert run._prerun_outcome(prerun_record, rep) == 0
    assert any("Prerun" in line and status in line for line in rep.lines)
