# codechi:test zit
"""Only actual codeteam2 run commands for the selected checkout count."""
import signal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

from dan.landing.validation.loops import loop_processes, restart_loops
from dan.model.process import Result
from dan.testing.validation import validation_inputs


def listing_pids(program, listing):
    ports = validation_inputs()
    ports.proc.programs["ps"] = lambda invocation: (0, Result(0, listing.encode()))
    ports.files.links[Path("teams")] = Path("/work/teams")
    return loop_processes(ports, program)


X = Path("/x/v2/bin/codeteam2")


HOMEBREW = ("  372 /opt/homebrew/Cellar/python@3.15/3.15.0_1/Frameworks/Python.framework/Versions/3.15/"
            "Resources/Python.app/Contents/MacOS/Python /Users/bob/devlop/codeteam/v2/bin/codeteam2 run "
            "/Users/bob/devlop/codeteam/teams/codeteam.toml\n")
PRODUCTION = Path("/Users/bob/devlop/codeteam/v2/bin/codeteam2")


def test_loop_processes():
    rows = [
        ("homebrew_framework_python", PRODUCTION, HOMEBREW,
         {Path("/Users/bob/devlop/codeteam/teams/codeteam.toml"): [372]}),
        ("usr_bin_python3", X, "  373 /usr/bin/python3 /x/v2/bin/codeteam2 run /m/a.toml\n",
         {Path("/m/a.toml"): [373]}),
        ("python315", X, "  374 python3.15 /x/v2/bin/codeteam2 run /m/a.toml\n", {Path("/m/a.toml"): [374]}),
        ("python_flags", X, "  375 python3 -u /x/v2/bin/codeteam2 run /m/a.toml\n",
         {Path("/m/a.toml"): [375]}),
        ("direct_script", X, "  376 /x/v2/bin/codeteam2 run /m/a.toml\n", {Path("/m/a.toml"): [376]}),
        ("ignores_session", X, "  900 claude --session example codeteam2 run /m/a.toml\n", {}),
        ("ignores_shell_wrapper", X, "  901 /bin/zsh -c /x/v2/bin/codeteam2 run /m/a.toml\n", {}),
        ("ignores_quoted_shell_wrapper", X, "  903 zsh -c 'cd /x && python3 codeteam2 run /m/a.toml'\n", {}),
        ("ignores_grep", X, "  902 grep codeteam2 run\n", {}),
    ]
    failed = []
    for row_id, program, listing, expected in rows:
        try:
            assert listing_pids(program, listing) == expected
        except Exception as exc:
            failed.append(row_id)
            print(f"  FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"


def test_loop_processes_relative_manifest():
    assert listing_pids(X, "  377 python3 /x/v2/bin/codeteam2 run teams/a.toml\n") == {
        Path("/work/teams/a.toml"): [377]}


def test_loop_processes_groups_mixed_listing():
    listing = (HOMEBREW +
               "  378 python3 /x/v2/bin/codeteam2 run /Users/bob/devlop/codeteam/teams/codeteam.toml\n"
               "  900 claude --session example codeteam2 run /m/a.toml\n"
               "  901 /bin/zsh -c /x/v2/bin/codeteam2 run /m/a.toml\n"
               "  903 zsh -c 'cd /x && python3 codeteam2 run /m/a.toml'\n"
               "  902 grep codeteam2 run\n")
    assert listing_pids(PRODUCTION, listing) == {
            Path("/Users/bob/devlop/codeteam/teams/codeteam.toml"): [372]}
    assert listing_pids(X, listing) == {Path("/Users/bob/devlop/codeteam/teams/codeteam.toml"): [378]}


def loop(ports, name):
    root = ports.root / name
    team = SimpleNamespace(root=root, manifest=root / f"{name}.toml",
                           m={"worktree_root": str(root), "seats": {"orchestrator": "Skippy"}},
                           notify=Mock())
    ports.proc.programs["loop"] = lambda invocation: (60, Result(0))
    pid = ports.proc.spawn_detached(["loop", name])
    return team, pid


def test_restart_loops_ensure_loop_failure_logs_note_and_continues(capsys):
    ports = validation_inputs()
    failed, first = loop(ports, "failed")
    healthy, second = loop(ports, "healthy")
    starts = []

    def ensure(request):
        starts.append(request.argv)
        return 0, Result(2 if len(starts) == 1 else 0)

    ports.proc.programs[str(X)] = ensure
    with patch.object(ports.proc, "signal", wraps=ports.proc.signal) as kill:
        restart_loops(ports, [failed, healthy], "0123456789abcdef",
                      {failed.manifest: [first], healthy.manifest: [second]}, X)
    assert kill.call_args_list == [call(first, signal.SIGTERM), call(second, signal.SIGTERM)]
    assert starts == [(str(X), "ensure-loop", str(team.manifest)) for team in (failed, healthy)]
    failed.notify.assert_called_once()
    recipient, kind, text = failed.notify.call_args.args
    assert (recipient, kind) == ("Skippy", "NOTE")
    assert "Could not restart codeteam2 loop for failed at 0123456789: ensure-loop failed:" in text
    assert "exit status 2" in text
    assert capsys.readouterr().err == text + "\n"
    healthy.notify.assert_called_once_with("Skippy", "NOTE",
        "Restarted codeteam2 loop for healthy at 0123456789; no session ended.")


def held_loop(ports, lock=None):
    stuck, pid = loop(ports, "stuck")
    lock = lock or stuck.root / "team/v2/run.lock"
    ports.files.ensure_folder(lock.parent)
    return stuck, pid, lock, ports.files.lock(lock)


@pytest.mark.parametrize("worktree_root,lock", [
    ("/checkout/stuck", Path("/checkout/stuck/team/v2/run.lock")),
    ("~/teams/stuck", Path("/home/user/teams/stuck/team/v2/run.lock")),
    (None, Path("/home/user/devlop/team-stuck/team/v2/run.lock")),
], ids=["absolute-root", "home-root", "default-root"])
def test_restart_loops_lock_timeout_logs_note_and_continues(capsys, worktree_root, lock):
    ports = validation_inputs()
    stuck, first, lock, held = held_loop(ports, lock)
    if worktree_root is None:
        del stuck.m["worktree_root"]
    else:
        stuck.m["worktree_root"] = worktree_root
    stuck.m["product"] = "other"
    healthy, second = loop(ports, "healthy")
    starts = []
    ports.proc.programs[str(X)] = lambda request: (starts.append(request.argv) or 0, Result(0))
    with patch.object(ports.files, "lock", wraps=ports.files.lock) as acquire, \
            patch.object(ports.clock, "sleep", wraps=ports.clock.sleep) as sleep:
        restart_loops(ports, [stuck, healthy], "0123456789abcdef",
                      {stuck.manifest: [first], healthy.manifest: [second]}, X)
    assert acquire.call_count >= 2
    assert all(attempt == call(lock, timeout=0, mode=0o666) for attempt in acquire.call_args_list)
    assert sleep.call_args_list[0] == call(0.1)
    assert ports.clock.monotonic() == 30
    ports.files.unlock(held)
    assert starts == [(str(X), "ensure-loop", str(healthy.manifest))]
    message = "Could not restart codeteam2 loop for stuck at 0123456789: run.lock still held after 30 s."
    stuck.notify.assert_called_once_with("Skippy", "NOTE", message)
    assert capsys.readouterr().err == message + "\n"
    healthy.notify.assert_called_once_with("Skippy", "NOTE",
        "Restarted codeteam2 loop for healthy at 0123456789; no session ended.")


def test_restart_loops_waits_for_lock_release_before_ensure_loop():
    ports = validation_inputs()
    team, pid, lock, held = held_loop(ports)
    events = []
    ports.clock.call_later(0.1, lambda: ports.files.unlock(held))
    acquire, release = ports.files.lock, ports.files.unlock

    def try_lock(path, **kwargs):
        assert (path, kwargs) == (lock, dict(timeout=0, mode=0o666))
        events.append("try")
        return acquire(path, **kwargs)

    def unlock(token):
        if token != held:
            events.append("unlock")
        release(token)

    def ensure(request):
        events.append("ensure-loop")
        return 0, Result(0)

    ports.proc.programs[str(X)] = ensure
    with patch.object(ports.files, "lock", try_lock), patch.object(ports.files, "unlock", unlock):
        restart_loops(ports, [team], "0123456789abcdef", {team.manifest: [pid]}, X)
    assert events == ["try", "try", "unlock", "ensure-loop"]
    team.notify.assert_called_once_with("Skippy", "NOTE",
        "Restarted codeteam2 loop for stuck at 0123456789; no session ended.")
