# codechi:test zit
"""Fallback waits and job logs with a deterministic queue and clock."""
import json
import re
import shlex
import sys
from dataclasses import replace

import pytest
from dan.model.process import Result
from dan.timefmt.ran import JOB_RAN
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.run_here import fallback_child


@pytest.mark.parametrize("fresh,pid,ends,wait,exit_code,nested,fake_clock,beat_at,start_wait,tick,joined", [
    pytest.param(False, None, False, 3, 4, False, True, None, None, "0.2", False, id="hung-at-submit"),
    pytest.param(False, None, False, 4, 4, False, True, None, None, "0.75", False, id="busy-uneven-tick"),
    pytest.param(True, None, False, 4, 4, False, True, None, None, "0.2", False, id="stale-after-submit"),
    pytest.param(False, None, False, 4, 4, False, True, 2, None, "0.2", False, id="runner-beats-after-start"),
    pytest.param(False, None, False, 4, 4, False, True, None, "5", "0.2", False, id="start-wait-capped"),
    pytest.param(False, None, False, 4, 4, False, True, None, "5", "0.25", True, id="joined-restart-deadline"),
    pytest.param(False, None, False, 4, 4, False, True, None, "5", "0.75", True, id="joined-restart-uneven-tick"),
    pytest.param(False, None, True, 0, 0, False, True, None, None, "5", False, id="zero-wait-unlimited"),
    pytest.param(False, None, True, 30, 0, False, False, None, None, "0.2", False, id="busy-ends"),
    pytest.param(False, "dead", False, 3, 0, False, True, None, None, "0.2", False, id="dead-pid"),
    pytest.param(False, 0, False, 3, 0, False, True, None, None, "0.2", False, id="zero-pid"),
    pytest.param(False, -1, False, 3, 0, False, True, None, None, "0.2", False, id="negative-pid"),
    pytest.param(False, "123", False, 3, 0, False, True, None, None, "0.2", False, id="non-int-pid"),
    pytest.param(False, None, False, None, 0, False, True, None, None, "0.2", False, id="no-wait"),
    pytest.param(False, None, False, 3, 0, True, True, None, None, "0.2", False, id="nested"),
])
def test_submit_fallback_waits_for_tree(checkout, tmp_path, fresh, pid, ends, wait, exit_code,
                                        nested, fake_clock, beat_at, start_wait, tick, joined):
    p = checkout.ports
    queue, env, files = p.queue, p.env, p.files
    files.ensure_folder(queue)
    p.proc.programs["/usr/bin/true"] = lambda call: (0, Result(0))
    env.update(CODETEAM_BUILDQ_TICK=tick, CODETEAM_BUILDQ_START_WAIT="0.5", CODETEAM_BUILDQ_STALE="1",
               CODETEAM_BUILDQ_LAUNCH="/usr/bin/true", PYTHONUNBUFFERED="1", ZONE_CHECK="0")
    if beat_at is not None:
        env.update(CODETEAM_BUILDQ_START_WAIT="5", CODETEAM_BUILDQ_STALE="100")
    env["CODETEAM_BUILDQ_START_WAIT"] = start_wait or env["CODETEAM_BUILDQ_START_WAIT"]
    if pid == "dead":
        pid = p.proc.start_job(["/usr/bin/true"], stream=False)
        p.proc.wait(pid)
    busy = {"ticket": "busy", "kind": "run", "class": "dev", "state": "running", "submitted": p.clock.now(),
            "key": "lane zonetool", "command": ["true"], "worktree": str(p.cwd),
            "test_flags": [], "record": str(tmp_path / "busy-record"), "pid": pid}
    busy_file = queue / "busy.json"
    if not nested and beat_at is None and not joined:
        files.write_atomic(busy_file, json.dumps(busy))
    marker = tmp_path / "ran"
    command = ["/usr/bin/touch", str(marker)]
    if joined:
        busy.update(state="queued", key="", command=command)
        files.write_atomic(busy_file, json.dumps(busy))
    if nested:
        tool = str(p.root / "bin/zone-tool")
        command = ["sh", "-c", shlex.join([tool, "job", "submit", "--class", "dev", "--wait", "3", "--", *command])]
    args = ["--class", "dev"]
    if wait is not None:
        args += ["--wait", str(wait)]
    if joined:
        args += ["--single"]
    waiting = "WAITING: the runner is not responding and a job is running in this worktree; waiting for it before running here"
    if not joined:
        files.lock(queue / ".runner.lock")
    beat = queue.parent / "queue-runner.json"

    def heartbeat(age=0):
        files.write_atomic(beat, json.dumps({"beat": p.clock.now() - age}))

    if beat_at is None:
        heartbeat(0 if fresh else 100)
    else:
        p.clock.call_later(beat_at, heartbeat)
    if ends:
        p.clock.call_later(120 if wait == 0 else 2,
                           lambda: files.write_atomic(busy_file, json.dumps(dict(busy, state="done"))))

    def touch(call):
        files.write_atomic(call.argv[1], "")
        return 0, Result(0)

    if nested:
        def child(call):
            ticket = call.argv[3]

            def run():
                holder = json.loads(files.read_text(queue / f"{ticket}.json"))["pid"]
                fallback_child(queue, ticket, list(call.argv[4:]), ports=replace(p, env=call.env, pid=holder))

            p.clock.call_later(0, run)
            return 10, Result(0)

        def submit(call):
            ticket = call.env["CODETEAM_BUILDQ_TICKET"]
            holder = json.loads(files.read_text(queue / f"{ticket}.json"))["pid"]
            p.read_table = lambda: {42: (holder, 0.0), holder: (1, 0.0)}
            code = cmd_job_submit(shlex.split(call.argv[-1])[3:], ports=replace(p, env=call.env, pid=42))
            return 0, Result(code)

        p.proc.programs[sys.executable] = child
        p.proc.programs["sh"] = submit
    p.proc.programs["/usr/bin/touch"] = touch
    process = checkout.run(cmd_job_submit, *args, "--", *command)
    stdout, stderr = process.stdout, process.stderr
    submitted = [json.loads(files.read_text(queue / name)) for name in files.list_folder(queue)
                 if name.endswith(".json") and name != "busy.json"]
    assert process.returncode == exit_code, stdout + stderr
    if nested:
        assert files.exists(marker)
        assert len(submitted) == 1 and submitted[0]["fallback"] is True and submitted[0]["state"] != "queued"
    elif pid is not None:
        assert waiting not in stdout
        assert files.exists(marker)
        assert len(submitted) == 1
        assert submitted[0].get("fallback") is True
    elif wait is None:
        queued = "QUEUED: the runner is not responding and a job is running in this worktree; the job stays queued for the runner"
        assert stdout.splitlines().count(queued) == 1, stdout + stderr
        assert waiting not in stdout
        assert not files.exists(marker)
        assert len(submitted) == 1
        assert submitted[0]["state"] == "queued"
        assert stdout.splitlines()[-1] == submitted[0]["ticket"]
    else:
        assert stdout.splitlines().count(waiting) == (0 if beat_at is not None or joined else 1), stdout + stderr
        if ends:
            assert files.exists(marker)
        else:
            assert "WAITING: zone-tool job wait " in stdout
            assert not files.exists(marker)
            if joined:
                assert not submitted
                submitted = [json.loads(files.read_text(busy_file))]
            assert len(submitted) == 1
            assert submitted[0]["state"] == "queued"
            assert f"WAITING: zone-tool job wait {submitted[0]['ticket']}" in stdout.splitlines()
    if fake_clock and pid is None and not nested and wait is not None:
        if wait == 0:
            assert p.clock.monotonic() > 100
        else:
            assert wait <= p.clock.monotonic() <= wait + 0.21


def test_submit_fallback_logs_and_reports_run(checkout):
    p = checkout.ports
    queue = p.queue
    p.env.update(ZONE_CHECK="0", CODETEAM_BUILDQ_LAUNCH="/nonexistent")

    def report(call):
        echo, delay = call.argv[-1].split("; sleep ")
        return float(delay), Result(0, (echo.removeprefix("echo ") + "\n").encode())

    p.proc.programs["sh"] = report
    result = checkout.run(cmd_job_submit, "--class", "dev", "--wait", "10", "--",
                          "sh", "-c", "echo fallback-run-marker-7382; sleep 2")

    assert result.returncode == 0, result.stdout + result.stderr
    jobs = [queue / f for f in p.files.list_folder(queue) if f.endswith(".json")]
    assert len(jobs) == 1
    ticket = json.loads(p.files.read_text(jobs[0]))["ticket"]
    log = queue / f"{ticket}.log"
    assert p.files.info(log).is_file, f"missing job log {log}"
    assert "fallback-run-marker-7382" in p.files.read_text(log)
    lines = result.stdout.splitlines()
    assert lines.count("fallback-run-marker-7382") == 1
    marker_index = lines.index("fallback-run-marker-7382")
    ran_lines = [i for i, line in enumerate(lines) if re.fullmatch(
        rf"zone-tool: queued \d+ s, ran \d+ s \(job {re.escape(ticket)}(?:, build \d+ s)?\)", line)]
    assert len(ran_lines) == 1, result.stdout
    assert marker_index < ran_lines[0]
    timings = re.fullmatch(
        rf"zone-tool: queued (\d+) s, ran (\d+) s \(job {re.escape(ticket)}(?:, build \d+ s)?\)",
        lines[ran_lines[0]],
    )
    job = json.loads(p.files.read_text(jobs[0]))
    assert timings.groups() == (f"{job['started'] - job['submitted']:.0f}",
                                f"{job['finished'] - job['started']:.0f}")
    assert int(timings.group(2)) >= 2
    assert re.fullmatch(r"zone-test: PASS \(exit 0\); record .+", lines[ran_lines[0] + 1])
    assert len(JOB_RAN.findall(result.stdout)) == 1
