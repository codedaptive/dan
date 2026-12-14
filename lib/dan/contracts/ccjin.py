"""Each proof scenario runs unchanged against the matching CLI and in-memory store."""
import pytest

from dan.model import jin as model
from dan.model.errors import JinError

pytest_plugins = ["dan.contracts.program.ccjin"]


def _result(answer, outcome):
    assert model.Proof.__required_keys__ <= answer.keys()
    assert answer["inventory"] == 1 and not answer["remaining"] and not answer["refusal"]
    row, = answer["tests"]
    assert model.TestResult.__required_keys__ <= row.keys()
    assert row["test"] and row["result_id"] and row["outcome"] == outcome and not row["disputed"]
    return row["result_id"]


def test_proof(project):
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
    jin, root, _, _ = project
    refused = jin.proven(root, "does-not-exist")
    assert refused["exit"] == 4 and refused["refusal"] and not refused["ran"]


def test_receipts(receipts):
    jin, root, edit, save = receipts
    assert jin.version(root) >= (0, 4, 0)
    check, = jin.checks(root)["checks"]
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
    jin, root, edit, _ = receipts
    for value, exit_code in ((True, 0), (False, 1)):
        edit(value)
        answer = jin.run_checks(root, command=("grep", "-q", "assert True", "tests/test_one.py"))
        assert answer["exit"] == exit_code and answer["checks"][0]["receipt"]


def test_no_match(receipts):
    jin, root, _, _ = receipts
    answer = jin.status(root, level="absent")
    assert answer["exit"] == 2 and not answer["checks"]
    assert jin.receipt(root, "does-not-exist")["exit"] == 2
    partial = jin.run_checks(root, ("example",), failed=True)
    assert partial["exit"] == 6 and partial["checks"][0]["verdict"] == "unproven"


def test_transport_error(broken_jin, tmp_path):
    for jin in broken_jin:
        for action in (jin.prove, jin.proven):
            with pytest.raises(JinError) as caught:
                action(tmp_path)
            assert str(caught.value)


def test_unrecorded(unrecorded):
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


@pytest.mark.parametrize("words,argv", [
    (["status", "--level", "unit", "pkg-test"], ["status", "--level", "unit", "pkg-test", "--json"]),
    (["run", "--", "bash", "pkg/check.sh"], ["run", "--json", "--", "bash", "pkg/check.sh"]),
])
def test_ccjin_json_flag_place(tmp_path, observed_jin, words, argv):
    jin, seen = observed_jin
    jin.answer(tmp_path, words, env={})
    assert seen == [["ccjin", *argv]]


def test_legacy_answer(receipts):
    jin, root, _, _ = receipts
    answer, output, _ = jin.answer(root, ["checks"], env=None, tail=True)
    assert answer["checks"][0]["id"] == "example"
    assert not output
    assert jin.display(root, ["run", "example"], env=None) == 0
    assert jin.execute(root, ["ccjin", "run", "example"], env=None) == 0


def test_receipt_counts(receipts):
    jin, root, edit, _ = receipts
    for value, made, answered in ((True, 1, 0), (True, 0, 1), (False, 1, 0)):
        edit(value)
        result, _, _ = jin.answer(root, ["run", "example"], env=None)
        check, = result["checks"]
        assert check["answered"] is bool(answered)
        assert (check["ran_seconds"] is not None) is bool(made)
        assert check["verdict"] == ("proven" if value else "failed")
        # A fully cached run can omit the savings section. Never infer a count for the ledger.
        if made or "saved" in result:
            assert result["saved"]["runs_made"] == made
            assert result["saved"]["runs_answered"] == answered
