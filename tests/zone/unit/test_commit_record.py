# codechi:test zit
"""zone-tool test's commit log and commit-record's answer in git and sparse-checkout repositories."""
import json

import pytest
from dan.zone.cmd_commit_record import cmd_commit_record
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_test_status import cmd_test_status
from dan.zone.record_path import record_path as keyed_record


@pytest.fixture
def sparse_repo(checkout, request):
    for name in ("src/a.txt", "docs/b.txt", "cargo-target/x", *request.param):
        checkout.write(name, "{}\n")
    checkout.git.stage(checkout.repo)
    checkout.git.commit(checkout.repo, "sparse")
    checkout.git.working(checkout.repo).sparse = ("src",)
    checkout.write("cargo-target/debug/out", "build output\n")
    return checkout


SKIPPED = (".test-record.json", ".test-record-extra.log", ".ledger.md", ".ledger-closed", ".comment-review")


def run_test(tool, key="k", result=0, cached=False, group=None):
    return tool(cmd_test, *(["--cached"] if cached else []), "--key", key, "--", "sh", "-c", f"exit {result}", group=group)


@pytest.mark.parametrize("skipped,record_path", [
    pytest.param(False, None, id="clean"),
    pytest.param(True, None, id="untracked-evidence-files-and-codegraph"),
    pytest.param(False, "pk/A/.test-record.json", id="tracked-nested-record-edited"),
])
def test_clean_pass_commit_record(checkout, skipped, record_path):
    repo, tool = checkout.root, checkout.run
    if skipped:
        for name in SKIPPED:
            checkout.write(name, "ignored\n")
        # D515: the CodeGraph server writes .codegraph/.gitignore, which git lists as untracked.
        checkout.write(".codegraph/.gitignore", "*\n!.gitignore\n")
    if record_path:
        checkout.write(record_path, "original\n")
        checkout.git.stage(checkout.repo, (record_path,))
        checkout.git.commit(checkout.repo, "track record")
        checkout.write(record_path, "edited\n")
    assert run_test(tool).returncode == 0
    record_file = keyed_record(repo, "k")
    record = json.loads(checkout.read(record_file))
    assert (record["commit"], record["clean"], record["group"]) == (checkout.git.resolve(checkout.repo), True, "unit")
    assert tool(cmd_test_status).returncode == 0
    answer = tool(cmd_commit_record, "HEAD")
    assert answer.returncode == 0, answer.stderr
    assert answer.stdout.startswith("PASS ")
    assert len(answer.stdout.splitlines()) == 1
    assert checkout.git.resolve(checkout.repo) in answer.stdout
    assert record_file.name in answer.stdout


def test_no_head_records_no_commit_and_not_clean(checkout):
    repo, tool = checkout.root, checkout.run
    checkout.git.repositories[checkout.repo].refs.pop("refs/heads/main")
    assert run_test(tool).returncode == 0
    record = json.loads(checkout.read(keyed_record(repo, "k")))
    assert (record.get("commit"), record.get("clean")) == (None, False)


@pytest.mark.parametrize("path,tracked,change", [
    pytest.param("pk/A/test_a.py", True, "write", id="tracked-change"),
    pytest.param("Package.resolved", False, "write", id="untracked-hash-ignore-file"),
    pytest.param("untracked.txt", False, "write", id="untracked-file"),
    pytest.param("docs/b.txt", True, "delete", id="tracked-deletion-with-untracked-cargo"),
    pytest.param("Package.resolved", True, "write", id="tracked-hash-ignore-change"),
    pytest.param("Package.resolved", True, "stage", id="staged-hash-ignore-change"),
    pytest.param("pk/A/test_a.py", True, "record-and-source", id="tracked-nested-record-and-source-edited"),
])
def test_change_is_not_clean(checkout, path, tracked, change):
    repo, tool = checkout.root, checkout.run
    if change == "record-and-source":
        checkout.write("pk/A/.test-record.json", "original\n")
        checkout.git.stage(checkout.repo, ("pk/A/.test-record.json",))
        checkout.git.commit(checkout.repo, "track record")
        checkout.write("pk/A/.test-record.json", "edited\n")
    if tracked:
        checkout.write(path, "tracked\n")
        checkout.git.stage(checkout.repo, (path,))
        checkout.git.commit(checkout.repo, "track")
    if change == "delete":
        checkout.remove(path)
        checkout.write("cargo-target/debug/out", "output\n")
    else:
        checkout.write(path, "new\n")
    if change == "stage":
        checkout.git.stage(checkout.repo, (path,))
    assert run_test(tool).returncode == 0
    answer = tool(cmd_commit_record, "HEAD")
    assert answer.returncode == 2, answer.stderr
    assert answer.stdout.startswith("none:")


@pytest.mark.parametrize("runs,args,code,prefix", [
    pytest.param([("k1", 0, None), ("k2", 1, None)], ["HEAD", "--key", "k1"], 0, "PASS ", id="key-filter-pass"),
    pytest.param([("k1", 0, None), ("k2", 1, None)], ["HEAD", "--key", "k2"], 1, "FAIL ", id="key-filter-fail"),
    pytest.param([("k1", 0, None), ("k2", 1, None)], ["HEAD"], 1, "FAIL ", id="any-failed-key"),
    pytest.param([("k", 1, None), ("k", 0, None)], ["HEAD", "--key", "k"], 0, "PASS ", id="newest-overrides-failure"),
    pytest.param([("k", 0, "integration")], ["HEAD"], 2, "none:", id="integration-record-does-not-count"),
    pytest.param([], ["no-such-commit"], 2, "none:", id="unresolvable-commit"),
])
def test_commit_record_answer(checkout, runs, args, code, prefix):
    tool = checkout.run
    for key, result, group in runs:
        assert run_test(tool, key, result, group=group).returncode == result
    answer = tool(cmd_commit_record, *args)
    assert answer.returncode == code, answer.stderr
    assert answer.stdout.startswith(prefix)
    assert code == 2 or len(answer.stdout.splitlines()) == 1


@pytest.mark.parametrize("case,outputs,result,code,prefix", [
    pytest.param("pass-skipped", ["= 3 passed, 2 skipped in 0.1s ="], "PASS", 2, "none:", id="pass-skipped"),
    pytest.param("no-tests", ["= 2 skipped in 0.1s ="], "NO TESTS", 2, "none:", id="no-tests"),
    pytest.param("clean-then-skipped", ["= 3 passed in 0.1s =", "= 3 passed, 2 skipped in 0.1s ="],
                 "PASS", 0, "PASS ", id="clean-then-skipped"),
    pytest.param("legacy-line", ["= 3 passed in 0.1s ="], "PASS", 0, "PASS ", id="legacy-line"),
])
def test_commit_record_skipped_proof(checkout, case, outputs, result, code, prefix):
    repo, tool = checkout.root, checkout.run
    for stats in outputs:
        run = tool(cmd_test, "--key", "k", "--", "sh", "-c", f"echo {stats}; exit 0")
        assert run.returncode == 0
    record = json.loads(checkout.read(keyed_record(repo, "k")))
    assert record["result"] == result
    if case != "legacy-line":
        assert record["skipped"] == 2
    if case == "legacy-line":
        log = repo / ".git/zone-test-commits.jsonl"
        entry = json.loads(checkout.read(log).splitlines()[-1])
        entry.pop("skipped", None)
        checkout.files.write_atomic(log, json.dumps(entry) + "\n")
    answer = tool(cmd_commit_record, "HEAD", "--key", "k")
    assert answer.returncode == code, answer.stderr
    assert answer.stdout.startswith(prefix)


@pytest.mark.parametrize("cached,dirty,head_code", [
    pytest.param(False, False, 2, id="record-belongs-to-original-commit"),
    pytest.param(True, False, 0, id="cached-answer-logs-at-new-commit"),
    pytest.param(True, True, 2, id="cached-answer-on-unclean-tree-not-logged"),
])
def test_record_at_a_later_commit(checkout, cached, dirty, head_code):
    repo, tool = checkout.root, checkout.run
    first = checkout.git.resolve(checkout.repo)
    assert run_test(tool, cached=cached).returncode == 0
    checkout.git.commit(checkout.repo, "second", allow_empty=True)
    if dirty:
        # Package.resolved is outside the code hash, so the record still answers, but the tree is not clean.
        checkout.write("Package.resolved", "new\n")
    if cached:
        again = run_test(tool, cached=True)
        assert again.returncode == 0
        assert "already recorded" in again.stdout
        assert ("not logged as unit evidence" in again.stdout) == dirty
        # D513: the answer names the commit its record was logged at.
        assert dirty or f"at commit {checkout.git.resolve(checkout.repo)[:10]}" in again.stdout
    assert tool(cmd_commit_record, "HEAD").returncode == head_code
    assert tool(cmd_commit_record, first).stdout.startswith("PASS ")


@pytest.mark.parametrize("result", ["HUNG", "TIMEOUT"])
def test_unfinished_record_fails_status_and_cannot_answer_cache(checkout, result):
    repo, tool = checkout.root, checkout.run
    assert run_test(tool).returncode == 0
    record_path = keyed_record(repo, "k")
    # Synthesize the outcome from a real record without waiting for a hung child.
    checkout.files.write_atomic(record_path, json.dumps(dict(json.loads(checkout.read(record_path)), result=result, exit=124)))
    assert tool(cmd_test_status).returncode == 1
    rerun = tool(cmd_test, "--cached", "--key", "k", "--", "sh", "-c", "echo ran; exit 0")
    assert rerun.returncode == 0, rerun.stderr
    assert "ran" in rerun.stdout.splitlines()


def test_clean_hung_commit_record_is_failure(checkout):
    repo, tool = checkout.root, checkout.run
    assert run_test(tool).returncode == 0
    log = repo / ".git/zone-test-commits.jsonl"
    entry = json.loads(checkout.read(log).splitlines()[-1])
    assert (entry["clean"], entry["group"]) == (True, "unit")
    # Append a HUNG outcome by hand to exercise lookup without a real hung process.
    checkout.files.append(log, json.dumps(dict(entry, result="HUNG", exit=124)) + "\n")
    answer = tool(cmd_commit_record, "HEAD", "--key", "k")
    assert answer.returncode == 1, answer.stderr
    assert answer.stdout.startswith("HUNG ")
    assert len(answer.stdout.splitlines()) == 1


@pytest.mark.parametrize("case,clean,sparse_repo", [
    pytest.param("sparse-src", True, (), id="sparse-untouched-with-cargo-output"),
    pytest.param("tracked-src", False, (), id="tracked-src"),
    pytest.param("untracked-src", False, (), id="untracked-src"),
    pytest.param("full-sparse", True, (), id="full-sparse-cargo-output"),
    pytest.param("full-sparse-tracked-cargo", False, (), id="full-sparse-tracked-cargo"),
    pytest.param("full-sparse-record", True, (".test-record-8254c329a928.json",), id="tracked-root-record"),
    pytest.param("nested-record", True, ("src/sub/.test-record.json",), id="tracked-nested-record"),
    pytest.param("record-and-source", False, ("src/sub/.test-record.json",), id="tracked-record-and-source"),
], indirect=["sparse_repo"])
def test_sparse_commit_evidence(sparse_repo, case, clean):
    checkout = sparse_repo
    ws, tool = checkout.root, checkout.run
    before = checkout.git.resolve(checkout.repo)
    if case.startswith("full-sparse"):
        checkout.git.working(checkout.repo).sparse = ("src", "docs", "cargo-target")
    edits = {"tracked-src": "src/a.txt", "untracked-src": "src/new.txt", "full-sparse-tracked-cargo": "cargo-target/x",
             "record-and-source": "src/a.txt"}
    if case in edits:
        checkout.write(edits[case], "edited\n")
    if case == "full-sparse-record":
        checkout.write(".test-record-8254c329a928.json", '{"old": true}\n')
    if case in ("nested-record", "record-and-source"):
        checkout.write("src/sub/.test-record.json", '{"old": true}\n')
    args = (cmd_test, "--cached", "--key", "k", "--", "sh", "-c", "exit 0")
    assert tool(*args).returncode == 0
    if case in ("full-sparse-record", "nested-record", "record-and-source"):
        assert json.loads(checkout.read(".test-record-8254c329a928.json"))["clean"] == clean
    answer = tool(*args)
    assert answer.returncode == 0, answer.stderr
    assert ("not logged as unit evidence" in answer.stdout) != clean
    record = tool(cmd_commit_record, "HEAD")
    assert record.returncode == (0 if clean else 2), record.stdout + record.stderr
    assert not clean or record.stdout.startswith("PASS ")
    head = checkout.git.resolve(checkout.repo)
    assert head == before
    assert not clean or head in record.stdout
