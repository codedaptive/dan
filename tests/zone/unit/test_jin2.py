# codechi:test zit
import pytest

from dan.fakes.ccjin import Check
from dan.testing.zone import Checkout
from dan.zone.answer_gone_job import answer_gone_job
from dan.zone.cmd_commit_record import cmd_commit_record
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_one import cmd_test_one
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_test_status import cmd_test_status
from dan.zone.job_line import job_line
from dan.zone.print_done import print_done
from dan.zone.read_jobs import read_jobs
from dan.zone.submit_exit import submit_exit


@pytest.fixture
def team(zone_ports):
    p = zone_ports
    path = p.cwd / "team.toml"
    p.files.write_text(path, "[land]\njin = 2\n")
    p.env.update(CODETEAM_MANIFEST=str(path), CODETEAM_ZONE="pkg", PATH="/job/tools")
    p.jin.tests["case"] = Check(("pkg",), lambda files: files["pkg/x"] == "ok")
    p.jin.files["pkg/x"] = "ok"
    return p


@pytest.mark.parametrize("command,args", [
    (cmd_test_one, ["src/unknown"]), (cmd_test_one, ["."]), (cmd_test_one, ["file.rs"]),
    (cmd_test, ["--single", "--cached", "--scope", "pkg", "--", "cargo", "test"]),
])
def test_proves_tree_only(team, command, args, capsys):
    team.env.update(CODETEAM_CCJIN_INNER="1", PYTEST_ARGS="-k missing")
    assert command(args, ports=team) == 0
    assert team.jin.calls == [("prove", team.cwd, "zut", None, None, team.env)]
    assert not team.proc.processes
    text = capsys.readouterr().out
    assert "case  pass  0000000000000001" in text and "inventory 1, answered 0, ran 1, remaining 0" in text


@pytest.mark.parametrize("state,code,detail", [
    ("empty", 0, "inventory 0"), ("refused", 2, "codechi:test"), ("failed", 1, "case  fail"),
])
def test_proof_exit(team, state, code, detail, capsys):
    if state == "empty":
        team.jin.tests.clear()
    elif state == "refused":
        team.jin.recorded = False
    else:
        team.jin.files["pkg/x"] = "bad"
    assert cmd_test(["--", "ignored"], ports=team) == code
    assert detail in capsys.readouterr().out


@pytest.mark.parametrize("reader", [cmd_commit_record, cmd_test_status])
@pytest.mark.parametrize("state,code", [
    ("clean", 0), ("failed", 1), ("disputed", 1), ("empty", 0),
])
def test_commit_proof(team, reader, state, code, capsys):
    repo = Checkout(team, {"pkg/x": "bad" if state == "failed" else "ok"})
    tip = repo.git.resolve(repo.repo)
    jin = team.jin
    jin.files["pkg/x"] = repo.read("pkg/x")
    if state == "empty":
        jin.tests.clear()
    if state == "disputed":
        proof = jin.prove(repo.root, level="zut")
        jin.disputed.add(proof["tests"][0]["result_id"])
        jin.calls.clear()
    args = ["HEAD", "--key", "unused"] if reader is cmd_commit_record else []
    assert reader(args, ports=team) == code
    assert jin.calls == [("prove", repo.root, "zut", None, None, team.env)]
    if state != "empty":
        assert "0000000000000001" in capsys.readouterr().out


@pytest.mark.parametrize("state,code", [("ok", 0), ("bad", 1), ("missing", 1), ("unrecorded", 2)])
def test_registered_coverage(team, state, code):
    Checkout(team, {"pkg/x": state, "other/y": "ignored"})
    team.jin.files["pkg/x"] = state
    if state == "unrecorded":
        team.jin.has_store = False
    elif state != "missing":
        team.jin.prove(team.cwd, level="zut")
    assert cmd_covered([], ports=team) == code
    assert team.jin.calls[-1] == ("tests-for", team.cwd, ["pkg/x"], team.env)


@pytest.mark.parametrize("installed,code", [(False, 2), (True, 4)])
def test_submit_never_claims_queued_proof(team, installed, code, capsys):
    team.env.update(CODETEAM_BUILDQ_LAUNCH="absent", CODETEAM_WARMING="1")
    team.which = lambda name, path: path + "/" + name if installed and path == "/job/tools" and name == "ccjin" else None
    assert cmd_job_submit(["--class", "dev", "--wait", "0", "--", "pytest"], ports=team) == code
    assert not team.jin.calls
    output = capsys.readouterr()
    if installed:
        job, = read_jobs(team.queue, ports=team)
        assert job["state"] == "queued" and job["record"] is None
        assert f"WAITING: zone-tool job wait {job['ticket']}" in output.out
    else:
        assert "ccjin is not on PATH" in output.err and not team.files.exists(team.queue)


@pytest.mark.parametrize("hung,runner,pid,code,output", [
    (False, "held", 100, 4, "WAITING: the job's process is gone; buildq's runner settles it\n"
                            "WAITING: zone-tool job wait T\n"),
    (True, "absent", 100, 3, "BROKEN: the runner is not responding and the job's process is gone (exit unknown)\n"),
    (False, "absent", 100, 3, "BROKEN: no runner holds the queue and the job process is gone (exit unknown)\n"),
    (False, "absent", None, 3, "BROKEN: no runner holds the queue and the job process is gone (exit unknown)\n"),
])
def test_gone_proof_waits_for_runner(team, hung, runner, pid, code, output, capsys):
    team.files.ensure_folder(team.queue)
    lock = team.files.lock(team.queue / ".runner.lock") if runner == "held" else None
    job = dict(env=team.env, ticket="T", pid=pid)
    try:
        assert answer_gone_job(team.queue, job, ports=team, hung=hung) == (code, job)
        assert capsys.readouterr().out == output
        assert submit_exit(3, {"exit": 8}, team.env, ports=team) == 3
    finally:
        if lock is not None:
            team.files.unlock(lock)


def test_result_ids(team, capsys):
    job = {"ticket": "T", "class": "dev", "state": "done", "record": None, "exit": 1, "result_ids": ["a", "b"]}
    assert job_line(job, ports=team).endswith(" results=a,b")
    print_done(team.queue, job, ports=team)
    assert capsys.readouterr().out.splitlines() == ["result a", "result b", "zone-test: FAIL (exit 1)"]
