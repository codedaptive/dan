# codechi:test zit
"""Boundary cases for jobs formerly exercised through the whole landing program."""

import signal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import call, patch

import pytest
from dan.landing.api_delta.declarations import api_classify
from dan.landing.landing.steps import run_steps, step_results, stop_steps
from dan.landing.runners.jobs import service_jobs
from dan.landing.runners.service import cmd_service
from dan.landing.shared.records import open_records, team_type
from dan.model.process import Result
from landing_cases import memory


def test_public_delta_keeps_signature_changes_and_excludes_moves():
    team = SimpleNamespace(zones={"a": ["src"]})
    diff = """+++ b/src/a.rs
-pub fn changed() {}
+pub fn changed(x: i32) {}
-pub fn moved() {}
-pub fn gone() {}
+++ b/src/b.rs
+pub fn moved() {}
+pub fn fresh() {}
+++ b/outside/a.rs
+pub fn foreign() {}"""

    def absent(kind, name):
        return False

    assert api_classify(team, "a", diff, absent, absent) == {
        "removed": ["fn gone (src/a.rs)"],
        "changed": ["fn changed (src/a.rs)"],
        "added": ["fn fresh (src/b.rs)"],
    }


def test_body_only_change_leaves_interface_unchanged():
    team = SimpleNamespace(zones={"a": ["src"]})
    diff = """+++ b/src/a.rs
-    let x = 1;
+    let x = 2;"""

    def absent(kind, name):
        return False

    assert api_classify(team, "a", diff, absent, absent) == {"removed": [], "changed": [], "added": []}


def test_step_preserves_strict_text_and_newlines():
    ports = memory()
    ports.proc.programs["/bin/sh"] = lambda req: (1, Result(0, b"a\r\nb\r", b"c\n"))
    (row,) = step_results(ports, "/tree", [("check", "cmd")], {}, keep_text=True)
    assert (row["text"], row["tail"], row["outcome"], row["seconds"]) == ("a\nb\nc\n", ["a", "b", "c"], "PASS", 1)
    ports.proc.programs["/bin/sh"] = lambda req: (0, Result(0, b"\xff"))
    with pytest.raises(UnicodeDecodeError):
        step_results(ports, "/tree", [("bad", "cmd")], {})


def test_lab_team_and_record_round_trip():
    ports = memory()
    manifest = Path("/repo/team.toml")
    ports.files.write_text(
        manifest,
        'repo="/repo"\nworktree_root="/tree"\nmode="lab"\nbase="tip"\n'
        '[land]\nenabled=true\n[[lanes]]\nname="a"\npath="src"\nowns=["tests", "src"]\n',
    )
    team = team_type(ports)(manifest)
    assert team.landing == team.integration == team.exchange == "tip"
    assert team.zones == {"a": ["src", "tests"]}
    team.save_wo({"wo": "x"})
    ports.files.write_text(team.wo_file("bad"), "{")
    team.save_wo({"wo": "y.retired"})
    assert ports.files.read_text(team.wo_file("x")) == '{\n "wo": "x"\n}\n'
    assert open_records(ports, team) == [(team.wo_file("x"), {"wo": "x"})]


def test_failed_install_restores_existing_plist_and_removes_new_ones(capsys):
    ports = memory()
    team = SimpleNamespace(manifest=Path("/tree/name.toml"), dir=Path("/tree"))
    jobs = service_jobs(ports, team)
    old = jobs[0][2]
    ports.files.ensure_folder(old.parent)
    ports.files.write(old, b"previous")
    ports.launchd.bootstrap_errors = ["busy", "still busy"]
    with pytest.raises(SystemExit) as exc:
        cmd_service(ports, team, SimpleNamespace(action="install"), system="darwin")
    assert exc.value.code == 1
    assert "2 job(s) not installed" in capsys.readouterr().err
    assert ports.files.read_bytes(old) == b"previous"
    assert all(not ports.files.exists(path) for _, _, path, _ in jobs[1:])
    assert not ports.launchd.loaded


def test_runner_waits_for_every_job_without_a_limit():
    ports = memory()
    replies = iter([Result(0, b"checked"), Result(1, b"wrong answer"), Result(0, b"tested")])
    ports.proc.programs["/bin/sh"] = lambda req: (0, next(replies))
    with patch.object(ports.proc, "wait", wraps=ports.proc.wait) as wait:
        ok, lines = run_steps(ports, Path("/tree"), [("type check", "check"), ("tests A", "a"), ("tests B", "b")], {})
    assert ok is False
    assert lines == ["PASS type check (0 s)", "FAIL tests A (0 s)", "  | wrong answer", "PASS tests B (0 s)"]
    assert [proc.invocation.argv[2] for proc in ports.proc.processes.values()] == ["check", "a", "b"]
    assert wait.call_count == 3
    wait.assert_has_calls([call(pid) for pid in ports.proc.processes], any_order=True)
    assert all(proc.exit_signal is None for proc in ports.proc.processes.values())


def test_hung_job_fails_even_with_a_success_exit():
    ports = memory()
    ports.proc.programs["/bin/sh"] = lambda req: (0, Result(0, b"progress\nzone-test: HUNG\n"))
    ok, lines = run_steps(ports, "tree", [("tests A", "test")], {})
    assert ok is False
    assert lines == ["HUNG tests A (0 s)", "  | progress", "  | zone-test: HUNG"]


@pytest.mark.parametrize("zombie", [False, True], ids=["existing", "zombie"])
def test_an_interrupted_concurrent_run_stops_each_running_steps_process_group(monkeypatch, zombie):
    ports = memory()
    ports.proc.programs["job"] = lambda inv: (int(inv.argv[-1]), Result(0))
    running, ended = [ports.proc.start_job(["job", duration], new_session=True) for duration in ("10", "0")]
    jobs = [("a", 0.0, running), ("b", 0.0, ended)]
    if zombie:
        pid = ports.proc.start_job(["job", "10"], new_session=True)
        alive = ports.proc.pid_alive
        assert alive(pid)
        monkeypatch.setattr(ports.proc, "pid_alive", lambda other, **kwargs: other != pid and alive(other, **kwargs))
        jobs.append(("zombie", 0.0, pid))
    with patch.object(ports.proc, "signal", wraps=ports.proc.signal) as send:
        stop_steps(ports, jobs)
    send.assert_called_once_with(running, signal.SIGTERM, group=True)
    assert ports.proc.wait(running) == -signal.SIGTERM
    assert ports.proc.wait(ended) == 0


@pytest.mark.parametrize(
    "inherited,sep,expected",
    [
        ("/usr/bin:/bin", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/usr/bin", "/bin",
        ]),
        ("", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "", "/usr/bin", "/bin",
        ]),
        ("/x/bin:/usr/bin", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/x/bin", "/usr/bin", "/bin",
        ]),
        ("/opt/homebrew/bin:/repo/bin:/y", ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/y", "/usr/bin", "/bin",
        ]),
        (r"C:\Program Files\Git\cmd;C:\Users\u\.local\bin;C:\windows\system32;C:\windows", ";", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/home/user/.local/bin",
            r"C:\Program Files\Git\cmd", r"C:\Users\u\.local\bin", r"C:\windows\system32", r"C:\windows",
        ]),
        (None, ";", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/home/user/.local/bin",
        ]),
        (None, ":", [
            "/repo/bin", "/repo/v2/bin", "/home/user/.cargo/bin", "/opt/homebrew/bin",
            "/home/user/.local/bin", "/usr/bin", "/bin",
        ]),
    ],
    ids=["posix-defaults", "empty-path", "inherited-first", "deduplicate", "windows-path", "windows-none", "posix-none"],
)
def test_tool_path_preserves_first_occurrence(inherited, sep, expected):
    from dan.landing.shared.commands import tool_path

    assert tool_path(memory(), inherited, sep=sep).split(sep) == expected


def test_notices_return_while_delivery_is_still_running():
    from dan.landing.review.reports import tell_bob

    ports = memory()
    manifest = Path("/repo/team.toml")
    ports.files.write_text(manifest, 'repo="/repo"\nworktree_root="/tree"\n[land]\n'
                          'notify="notice {kind} {to} {text}"\nbob_notify="notice {title} {body}"\n')
    team = team_type(ports)(manifest)
    ports.proc.programs["/bin/sh"] = lambda invocation: (20, Result(0))
    start = ports.clock.monotonic()
    team.notify("Coord-A", "NOTE", "under review")
    tell_bob(team, "review done", "passed", ports=ports)
    assert ports.clock.monotonic() == start
    assert [p.invocation.argv for p in ports.proc.processes.values()] == [
        ("/bin/sh", "-c", "notice NOTE Coord-A 'under review'"), ("/bin/sh", "-c", "notice 'review done' passed")]
    assert all(ports.proc.pid_alive(pid) for pid in ports.proc.processes)


@pytest.mark.parametrize("verdict", ["PASS", "FAIL"])
def test_skipped_step_leaves_other_verdict_in_force(monkeypatch, verdict):
    from dan.landing.landing import steps

    def results(ports, tree, jobs, env, *, concurrent, on_result):
        assert not concurrent
        return [dict(name=name, outcome=status, seconds=0, tail=[])
                for (name, _), status in zip(jobs, ["SKIPPED", verdict], strict=True)]

    monkeypatch.setattr(steps, "step_results", results)
    ok, lines = run_steps(memory(), "/tree", [("skip", "a"), ("other", "b")], {}, concurrent=False)
    assert ok == (verdict == "PASS")
    assert lines == ["SKIPPED skip (0 s)", f"{verdict} other (0 s)"]
