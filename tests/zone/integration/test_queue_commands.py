# codechi:test zit
"""Queue client contracts, including the separate exit conventions of submit and wait."""
import hashlib
import re

import pytest
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.zone.cmd_job_status import cmd_job_status
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_job_wait import cmd_job_wait

TICKET = r"\d{8}-\d{6}-[a-f0-9]{6}"


def submit(runner, *options, command=("true",)):
    result = runner.repo.run(cmd_job_submit, *options, "--", *command)
    assert result.returncode == 0, result.stderr
    assert re.fullmatch(TICKET + "\n", result.stdout)
    return result.stdout.strip()


def test_ticket_fields(runner):
    p = runner.p
    flags = ["--key", "one pkg", "--scope", "pkg", "--timeout", "5400"]
    ticket = submit(runner, "--class", "dev", *flags)
    job = runner.jobs()[ticket]
    assert runner.starts == 1 and job["kind"] == "run" and job["class"] == "dev"
    assert job["key"] == "one pkg" and job["command"] == ["true"] and job["test_flags"] == flags
    assert job["state"] == "queued" and job["session"] == "S1" and job["team"] == "team-x"
    assert p.files.info(p.queue / (ticket + ".json")).mode == 0o600
    assert job["worktree"] == str(p.cwd) and job["tool"] == str(p.root / "bin/zone-tool")
    assert job["env"][env_name("CODETEAM_SESSION")] == "S1" and "PATH" in job["env"]
    key = hashlib.sha256(b"one pkg").hexdigest()[:12]
    assert job["record"] == str(p.cwd / f".test-record-{key}.json")
    assert job["warm_lock"] == str(p.cwd / ".git/codeteam-warm.lock")
    assert "submitter" in job and job["submitter"] is None


def test_bad_class_and_absent_runner(runner):
    with pytest.raises(SystemExit) as error:
        submit(runner, "--class", "bogus")
    assert error.value.code == 2 and not runner.jobs()
    status = runner.repo.run(cmd_job_status)
    assert status.returncode == 0 and status.stdout == "runner: not running\n"
    assert runner.repo.run(cmd_job_wait, "20990101-000000-abcdef", "--max", "1").returncode == 2


@pytest.mark.parametrize("existing", [True, False])
def test_private_queue_without_tmutil(runner, existing):
    if existing:
        runner.p.files.ensure_folder(runner.queue)
    submit(runner)
    assert runner.p.files.info(runner.queue).mode == 0o700


def test_single_and_status(runner):
    ticket = submit(runner, "--single")
    assert submit(runner, "--single") == ticket
    status = runner.repo.run(cmd_job_status)
    header, line = status.stdout.splitlines()
    assert status.returncode == 0 and re.fullmatch(r"budget 2/4 swap 1.00/8", header)
    assert "load" not in header and re.fullmatch(ticket + r" dev queued .*queued \d+ s", line)
    assert submit(runner, "--single", command=("other",)) != ticket
    assert len(runner.jobs()) == 2
    status = runner.repo.run(cmd_job_status, ticket)
    assert status.returncode == 0 and status.stdout.splitlines() == [header, line]


@pytest.mark.parametrize("listing_first", [True, False])
def test_single_listing_and_real_do_not_join(runner, listing_first):
    if listing_first:
        runner.p.env["LIST"] = "1"
    first = submit(runner, "--single", "--key", "one pkg")
    if listing_first:
        runner.p.env.pop("LIST")
    else:
        runner.p.env["LIST"] = "1"
    second = submit(runner, "--single", "--key", "one pkg")
    assert second != first
    assert len(runner.jobs()) == 2


@pytest.mark.parametrize("mode", ["queued", "warm", "stale", "submit", "joined", "busy", "busy-late"])
def test_queue_wait(runner, mode):
    if mode in ("busy", "busy-late"):
        p = runner.p
        p.files.ensure_folder(runner.queue)
        runner.save({"ticket": "busy", "kind": "run", "class": "dev", "state": "running",
                     "submitted": p.clock.now(), "key": "other", "command": ["other"],
                     "worktree": str(p.cwd), "test_flags": [], "record": str(p.cwd / "busy-record"), "pid": None})
        if mode == "busy":
            p.files.lock(runner.queue / ".runner.lock")
            runner.beat(1000)
        else:
            p.env[env_name("CODETEAM_BUILDQ_STALE")] = "1"
        result = runner.repo.run(cmd_job_submit, "--wait", "1" if mode == "busy" else "3", "--", "true")
        ticket, = set(runner.jobs()) - {"busy"}
    elif mode in ("submit", "joined"):
        if mode == "joined":
            ticket = submit(runner, "--single")
            runner.save(runner.jobs()[ticket], submitter=7)
        options = ("--single",) if mode == "joined" else ()
        result = runner.repo.run(cmd_job_submit, *options, "--wait", "1", "--", "true")
        if mode == "submit":
            ticket, = runner.jobs()
        else:
            assert list(runner.jobs()) == [ticket]
    else:
        ticket = submit(runner)
        if mode == "warm":
            runner.save(runner.jobs()[ticket], hold="warm")
        if mode == "stale":
            runner.beat(1000)
        result = runner.repo.run(cmd_job_wait, ticket, "--max", "1")
    assert result.returncode == 4 and runner.jobs()[ticket]["state"] == "queued"
    assert result.stdout.splitlines()[-1] == f"WAITING: zone-tool job wait {ticket}"
    if mode == "stale":
        assert "WAITING: the runner is not responding (last beat 1000 s ago)" in result.stdout.splitlines()
    elif mode not in ("busy", "busy-late"):
        assert "WAITING: queued, number 1 in class dev" in result.stdout
        assert result.stdout.splitlines()[0].endswith(", held: warm") == (mode == "warm")
    if mode in ("submit", "joined", "busy", "busy-late"):
        assert runner.jobs()[ticket]["submitter"] == (7 if mode == "joined" else None)


@pytest.mark.parametrize("verb,code", [("wait", 0), ("wait", 1), ("wait", None), ("submit", 0),
                                        ("submit", 1), ("submit", 3), ("submit", 4), ("submit", None), ("auto", 0)])
def test_completion(runner, verb, code):
    p = runner.p
    p.env["BASH_DEFAULT_TIMEOUT_MS"] = "86400000"
    p.proc.programs["test"] = lambda call: (0, Result(int(call.argv[1]), b"log-line\n"))
    command = ("test", str(code))
    p.clock.call_later(0.1, lambda: runner.tick(broken=code is None))
    if verb == "wait":
        ticket = submit(runner, command=command)
        result = runner.repo.run(cmd_job_wait, ticket, "--max", "0")
    else:
        result = runner.repo.run(cmd_job_submit, "--wait", "auto" if verb == "auto" else "0", "--", *command)
    if code is None:
        assert result.returncode == 3 and re.search("^BROKEN: .", result.stdout, re.MULTILINE)
    else:
        assert result.returncode == (0 if verb == "wait" else int(code != 0))
        assert "log-line" in result.stdout.splitlines()
        assert p.files.exists(p.cwd / ".test-record.json")
        verdict = "FAIL" if code else "PASS"
        assert result.stdout.splitlines()[-1] == f"zone-test: {verdict} (exit {code}); record {p.cwd}/.test-record.json"
    if verb in ("submit", "auto") and code == 0:
        ticket, = runner.jobs()
        assert runner.jobs()[ticket].get("submitter") == runner.p.pid


def test_answered_job(runner):
    ticket = submit(runner)
    job = runner.jobs()[ticket]
    runner.save(job, state="done", exit=0, result="PASS", finished=runner.p.clock.now(), answered=True)
    result = runner.repo.run(cmd_job_wait, ticket, "--max", "0")
    assert result.returncode == 0
    assert result.stdout.splitlines()[-1] == f"zone-test: PASS (exit 0); answered from record {job['record']}"


def test_dropped_env_refilled(runner):
    seen = {}
    runner.p.proc.programs["show"] = lambda call: (seen.update(call.env), (0, Result(0)))[1]
    ticket = submit(runner, command=("show",))
    runner.save(runner.jobs()[ticket], env_dropped=["API_TOKEN"])
    runner.p.env["API_TOKEN"] = "from-runner"
    runner.tick()
    assert seen.get("API_TOKEN") == "from-runner"
