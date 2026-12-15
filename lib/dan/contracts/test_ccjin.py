"""Each proof scenario runs unchanged against the matching CLI and in-memory store."""

import json

import pytest

from dan.model import jin as model
from dan.model.errors import JinError


def _result(answer, outcome):
    assert model.Proof.__required_keys__ <= answer.keys()
    assert answer["inventory"] == 1 and not answer["remaining"] and not answer["refusal"]
    (row,) = answer["tests"]
    assert model.TestResult.__required_keys__ <= row.keys()
    assert row["test"] and row["result_id"] and row["outcome"] == outcome and not row["disputed"]
    return row["result_id"]


def test_proof(project):
    """The installed runner records a pytest project, proves it and checks cache reuse across a Git commit."""
    jin, root, edit, save = project
    edit("True and True")
    before = jin.proven(root)
    assert before["exit"] == 1 and before["ran"] == 0
    run = jin.prove(root, base="HEAD")
    assert run["exit"] == 0 and run["ran"] == 1
    result_id = _result(run, "pass")
    cached = jin.prove(root)
    assert cached["exit"] == 0 and cached["ran"] == 0 and cached["answered"] == 1
    assert _result(cached, "pass") == result_id
    tip = save()
    edit(False)
    assert jin.proven(root)["exit"] == 1
    answer = jin.proven(root, tip)
    assert answer["exit"] == 0 and not answer["ran"]
    assert _result(answer, "pass") == result_id


def test_failed_check(project):
    """The installed runner records the project and runs pytest on both sides of a failing edit."""
    jin, root, edit, _ = project
    edit(False)
    run = jin.prove(root)
    assert run["exit"] == 1 and run["ran"] == 1
    failed = _result(run, "fail")
    read = jin.proven(root)
    assert read["exit"] == 1 and read["ran"] == 0
    assert _result(read, "fail") == failed
    edit(True)
    assert jin.prove(root)["exit"] == 0


def test_unknown_commit(project):
    """A recorded pytest project distinguishes an unknown Git commit from an unrecorded inventory."""
    jin, root, _, _ = project
    refused = jin.proven(root, "does-not-exist")
    assert refused["exit"] == 4 and refused["refusal"] and not refused["ran"]


def test_receipts(receipts):
    """The CLI creates and queries real receipts across a commit and a subsequent failing edit."""
    jin, root, edit, save = receipts
    assert jin.version(root) >= (0, 4, 0)
    (check,) = jin.checks(root)["checks"]
    assert check["id"] == "example" and check["covers"] == ["tests"]
    status = jin.status(root, ("tests/test_one.py",), level="unit")
    assert status["checks"][0]["verdict"] == "unproven"
    run = jin.run_checks(root, ("example",), level="unit", fresh=True)
    assert run["exit"] == 0
    result_id = run["checks"][0]["receipt"]
    assert result_id == jin.status(root, ("example",))["checks"][0]["receipt"]
    shown = jin.receipt(root, result_id)
    assert shown["check"]["id"] == "example" and shown["verdict"] == "proven"
    assert "tools" in shown
    assert jin.commit_receipts(root, save())["checks"][0]["receipt"] == result_id
    edit(False)
    assert jin.status(root)["checks"][0]["verdict"] == "unproven"
    assert jin.run_checks(root, ("example",))["exit"] == 1


def test_command_check(receipts):
    """The installed CLI runs the selected command twice in a private repository."""
    jin, root, edit, _ = receipts
    for value, exit_code in ((True, 0), (False, 1)):
        edit(value)
        answer = jin.run_checks(root, command=("grep", "-q", "assert True", "tests/test_one.py"))
        assert answer["exit"] == exit_code and answer["checks"][0]["receipt"]


def test_no_match(receipts):
    """The installed CLI queries an empty selection and absent receipt in a fresh Git project."""
    jin, root, _, _ = receipts
    answer = jin.status(root, level="absent")
    assert answer["exit"] == 2 and not answer["checks"]
    assert jin.receipt(root, "does-not-exist")["exit"] == 2
    partial = jin.run_checks(root, ("example",), failed=True)
    assert partial["exit"] == 6 and partial["checks"][0]["verdict"] == "unproven"


def test_transport_error(broken_jin, tmp_path):
    for jin in broken_jin:
        with pytest.raises(JinError):
            jin.tests_for(tmp_path, ["x.py"])
        for action in (jin.prove, jin.proven):
            with pytest.raises(JinError) as caught:
                action(tmp_path)
            assert str(caught.value)


def test_unrecorded(unrecorded):
    """The installed CLI inspects a newly committed project without a recorded inventory."""
    jin, root = unrecorded
    assert jin.proven(root)["exit"] == 4
    for _ in range(2):
        refused = jin.prove(root)
        assert refused["exit"] == 3 and refused["refusal"] and not refused["ran"]
        assert refused["inventory"] == 0
        read = jin.proven(root)
        assert read["exit"] == 1 and not read["ran"] and not read["inventory"]


@pytest.mark.parametrize("base", [None, "HEAD"])
def test_legacy_selection_required(receipts, base):
    """The CLI must observe the proof state before and after running the selected check."""
    jin, root, _, _ = receipts
    refused = jin.prove(root, base=base)
    assert refused["exit"] == 3 and "selectors" in refused["refusal"]
    assert not refused["ran"] and jin.proven(root)["exit"] == 1
    assert jin.run_checks(root, ("example",))["exit"] == 0
    assert jin.proven(root)["exit"] == 0


def test_batches(batched):
    jin, root = batched
    first = jin.prove(root)
    assert first["exit"] == 5 and first["remaining"] > 0 and first["ran"] > 0
    assert first["inventory"] == 61
    assert jin.proven(root)["exit"] == 1
    last = jin.prove(root)
    assert last["exit"] == 0 and not last["remaining"]
    assert first["ran"] + last["ran"] == 61
    assert len({row["result_id"] for row in jin.proven(root)["tests"]}) == 61


@pytest.mark.parametrize(
    "words,argv",
    [
        (["status", "--level", "unit", "pkg-test"], ["status", "--level", "unit", "pkg-test", "--json"]),
        (["run", "--", "bash", "pkg/check.sh"], ["run", "--json", "--", "bash", "pkg/check.sh"]),
    ],
)
def test_ccjin_json_flag_place(tmp_path, observed_jin, words, argv):
    jin, seen = observed_jin
    jin.answer(tmp_path, words, env={})
    assert seen == [["ccjin", *argv]]


def test_legacy_answer(receipts):
    """The CLI exercises captured, displayed and inherited output on the same project."""
    jin, root, _, _ = receipts
    answer, output, _ = jin.answer(root, ["checks"], env=None, tail=True)
    assert answer["checks"][0]["id"] == "example"
    assert not output
    assert jin.display(root, ["run", "example"], env=None) == 0
    assert jin.execute(root, ["ccjin", "run", "example"], env=None) == 0


def test_receipt_counts(receipts):
    """Three real check runs distinguish fresh, cached and invalidated receipts."""
    jin, root, edit, _ = receipts
    for value, made, answered in ((True, 1, 0), (True, 0, 1), (False, 1, 0)):
        edit(value)
        result, _, _ = jin.answer(root, ["run", "example"], env=None)
        (check,) = result["checks"]
        assert check["answered"] is bool(answered)
        assert (check["ran_seconds"] is not None) is bool(made)
        assert check["verdict"] == ("proven" if value else "failed")
        # A fully cached run can omit the savings section. Never infer a count for the ledger.
        if made or "saved" in result:
            assert result["saved"]["runs_made"] == made
            assert result["saved"]["runs_answered"] == answered


def test_landing_status_preserves_exit_and_selection(receipts):
    jin, root, _, _ = receipts
    words = ["status", "--level", "unit", "example", "--json"]
    before = jin.capture(root, words)
    assert before.returncode == 6
    assert json.loads(before.stdout)["checks"][0]["verdict"] == "unproven"
    assert jin.capture(root, ["run", "example"], capture="merged").returncode == 0
    after = jin.capture(root, words)
    assert after.returncode == 0
    assert json.loads(after.stdout)["checks"][0]["verdict"] == "proven"
    assert jin.capture(root, ["status", "--level", "absent", "--json"]).returncode == 2


def test_landing_streams_the_selected_checks(receipts):
    jin, root, edit, _ = receipts
    for value, code in [(True, 0), (False, 1)]:
        edit(value)
        pid = jin.start_checks(root, ["example"], env=None)
        assert isinstance(jin.proc.read_output(pid), bytes)
        assert jin.proc.wait(pid) == code
        assert jin.status(root)["exit"] == code


@pytest.mark.parametrize("base", [None, "HEAD"])
def test_refuse_implicit_selection(receipt_client, tmp_path, base):
    answer = receipt_client.prove(tmp_path, base=base)
    assert answer["exit"] == 3 and not answer["ran"] and not answer["tests"]
    assert "requires explicit check or path selectors" in answer["refusal"]
    assert ("from base HEAD" in answer["refusal"]) == (base == "HEAD")


def test_start_prove(batched):
    jin, root = batched
    log = str(root / "batch.log")
    env = {"CODETEAM_BUILDQ_TICKET": "T"}
    pid = jin.start_prove(root, env=env, log=log, nice=7)
    invocation = jin.proc.processes[pid].invocation
    assert invocation.argv == ("cjin", "prove", "--json")
    assert invocation.cwd == str(root) and invocation.env == env
    assert invocation.new_session and invocation.nice == 7
    assert jin.proc.wait(pid) == 5
    report = json.loads(jin.proc.logs[log])
    assert report["exit"] == 5 and report["ran"] == 60 and report["remaining"] == 1
    assert jin.proven(root)["answered"] == 60


def test_tests_for(batched):
    jin, root = batched
    assert jin.tests_for(root, []) == []
    assert jin.tests_for(root, ["tests/all"]) == []
    proof = jin.prove(root)
    rows = jin.tests_for(root, ["./tests/all", "tests/all", "untracked"])
    assert len(rows) == proof["ran"]
    assert {row["result_id"] for row in rows} == {test["result_id"] for test in proof["tests"]}
    assert all(set(row) == {"file", "test", "outcome", "result_id"} for row in rows)
    assert all(row["file"] == "tests/all" and row["outcome"] == "pass" for row in rows)
