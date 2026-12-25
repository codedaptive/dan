# codechi:test zut
import pytest
from dan.zone.print_done import print_done
from dan.zone.print_proof import print_proof
from dan.zone.proof import prove


@pytest.mark.parametrize(
    ("job", "expected"),
    [pytest.param(
        {"ticket": "j", "submitted": 100.0, "started": 400.4, "finished": 402.0, "exit": 0, "record": None},
        "zone-tool: queued 300 s, ran 2 s (job j)\nzone-test: PASS (exit 0)\n",
        id="no-record-path",
    ), pytest.param(
        {"ticket": "j", "submitted": 100.0, "started": 400.4, "finished": 402.0, "exit": -9, "state": "broken",
         "exit_reason": "killed by SIGKILL", "record": None},
        "zone-tool: queued 300 s, ran 2 s (job j)\n"
        "zone-test: BROKEN (exit -9, killed by SIGKILL)\n",
        id="signal-reason",
    ), pytest.param(
        {"ticket": "j", "submitted": 100.0, "started": 400.4, "finished": 402.0, "exit": 0,
         "exit_reason": None, "record": None},
        "zone-tool: queued 300 s, ran 2 s (job j)\nzone-test: PASS (exit 0)\n",
        id="null-reason",
    ), pytest.param(
        {"ticket": "j", "submitted": 100.0, "started": 400.4, "finished": 402.0, "exit": 8, "state": "broken",
         "record": None},
        "zone-tool: queued 300 s, ran 2 s (job j)\nzone-test: BROKEN (exit 8)\n",
        id="no-checks",
    ), pytest.param(
        {"ticket": "j", "submitted": 100.0, "started": 400.4, "finished": 402.0, "exit": 1, "record": None},
        "zone-tool: queued 300 s, ran 2 s (job j)\nzone-test: FAIL (exit 1)\n",
        id="exit-one",
    ), pytest.param(
        {"ticket": "j", "submitted": 100.0, "started": 400.4, "finished": 402.0, "exit": 65, "record": None},
        "zone-tool: queued 300 s, ran 2 s (job j)\nzone-test: FAIL (exit 65)\n",
        id="slot-job-no-record",
    )],
)
def test_print_done(zone_ports, tmp_path, capsys, job, expected):
    try:
        print_done(tmp_path, job, ports=zone_ports)
    except TypeError as exc:
        assert False, f"print_done raised {exc!r}"
    assert capsys.readouterr().out == expected


SUMMARY = "zone-test: PASS (exit 0); record /t/.test-record.json"


@pytest.mark.parametrize("job,expected", [
    pytest.param({"ticket": "20261113-180437-ea3aee", "submitted": 100.0, "started": 400.4,
                  "finished": 402.0, "exit": 0, "result": "PASS", "record": "/t/.test-record.json"},
                 ["zone-tool: queued 300 s, ran 2 s (job 20261113-180437-ea3aee)", SUMMARY], id="ran"),
    pytest.param({"ticket": "t1", "submitted": 1.0, "started": 1.0, "finished": 1.0, "exit": 0,
                  "result": "PASS", "answered": True, "record": "/t/.test-record.json"}, None, id="answered"),
    pytest.param({"ticket": "t2", "submitted": 1.0, "started": None, "finished": 5.0, "exit": 0,
                  "result": "PASS", "record": "/t/.test-record.json"}, None, id="no-start"),
])
def test_print_done_timings(zone_ports, job, expected, capsys):
    print_done(zone_ports.cwd / "absent", job, ports=zone_ports)
    lines = capsys.readouterr().out.splitlines()
    if expected is None:
        assert not any(line.startswith("zone-tool: queued") for line in lines)
    else:
        assert lines[-2:] == expected


@pytest.mark.parametrize("code,refusal,findings,tests,expected_exit,last_line", [
    pytest.param(0, None, [], [], 0, "ccjin prove: exit 0, inventory 0, answered 0, ran 0, remaining 0", id="exit-0"),
    pytest.param(1, None, [], [{"test": "test_example", "outcome": "fail", "result_id": "result-1",
                                "seconds": 0.1, "answered": False, "disputed": False}],
                 1, "ccjin prove: exit 1, inventory 1, answered 0, ran 1, remaining 0", id="exit-1"),
    pytest.param(3, "not declared", [], [], 2, "ccjin prove refused: not declared", id="exit-3"),
    pytest.param(5, "answer cap", [], [], 2, "Jin could not answer: answer cap", id="exit-5"),
    pytest.param(5, None, ["missing result"], [], 2, "Jin could not answer: ['missing result']", id="exit-5-findings"),
])
def test_prove_jin_exits(zone_ports, monkeypatch, capsys, code, refusal, findings, tests, expected_exit, last_line):
    proof = zone_ports.jin._refusal(code, refusal)
    proof.update(findings=findings, tests=tests, inventory=len(tests), ran=len(tests))
    monkeypatch.setattr(zone_ports.jin, "prove", lambda *args, **kwargs: proof)
    result = prove(zone_ports.cwd, ports=zone_ports)
    lines = capsys.readouterr().out.splitlines()
    printed_result = print_proof(proof)
    printed_lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("ccjin prove --level ")
    assert lines[1:] == printed_lines
    assert lines[-1] == last_line
    assert result == printed_result == expected_exit
