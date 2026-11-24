"""zone-tool test's commit log and commit-record's answer from it, in a git repo and in a sparse jj workspace."""
import json

import pytest

SKIPPED = (".test-record.json", ".test-record-extra.log", ".ledger.md", ".ledger-closed", ".comment-review")


def run_test(tool, key="k", result=0, cached=False, group=None):
    return tool("test", *(["--cached"] if cached else []), "--key", key, "--", "sh", "-c", f"exit {result}", group=group)


@pytest.mark.parametrize("skipped,test_group,record_path", [
    pytest.param(False, None, None, id="clean"),
    pytest.param(True, None, None, id="untracked-evidence-files-and-codegraph"),
    pytest.param(False, "  ", None, id="blank-group-is-unit"),
    pytest.param(False, None, "pk/A/.test-record.json", id="tracked-nested-record-edited"),
])
def test_clean_pass_commit_record(cli_repo, skipped, test_group, record_path):
    repo, env, tool, git = cli_repo
    if test_group is not None:
        env["CODETEAM_TEST_GROUP"] = test_group
    if skipped:
        for name in SKIPPED:
            (repo / name).write_text("ignored\n")
        # D515: the CodeGraph server writes .codegraph/.gitignore, which git lists as untracked.
        (repo / ".codegraph").mkdir()
        (repo / ".codegraph" / ".gitignore").write_text("*\n!.gitignore\n")
    if record_path:
        (repo / record_path).write_text("original\n")
        git("add", "-f", record_path)
        git("commit", "-qm", "track record")
        (repo / record_path).write_text("edited\n")
    assert run_test(tool).returncode == 0
    record_file = next(repo.glob(".test-record-*.json"))
    record = json.loads(record_file.read_text())
    assert (record["commit"], record["clean"], record["group"]) == (git("rev-parse", "HEAD"), True, "unit")
    assert tool("test-status").returncode == 0
    answer = tool("commit-record", "HEAD")
    assert answer.returncode == 0, answer.stderr
    assert answer.stdout.startswith("PASS ")
    assert len(answer.stdout.splitlines()) == 1
    assert git("rev-parse", "HEAD") in answer.stdout
    assert record_file.name in answer.stdout


def test_no_head_records_no_commit_and_not_clean(cli_repo):
    repo, _, tool, git = cli_repo
    git("update-ref", "-d", "HEAD")
    assert run_test(tool).returncode == 0
    record = json.loads(next(repo.glob(".test-record-*.json")).read_text())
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
def test_change_is_not_clean(cli_repo, path, tracked, change):
    repo, _, tool, git = cli_repo
    if change == "record-and-source":
        (repo / "pk/A/.test-record.json").write_text("original\n")
        git("add", "-f", "pk/A/.test-record.json")
        git("commit", "-qm", "track record")
        (repo / "pk/A/.test-record.json").write_text("edited\n")
    if tracked:
        (repo / path).parent.mkdir(exist_ok=True)
        (repo / path).write_text("tracked\n")
        git("add", path)
        git("commit", "-qm", "track")
    if change == "delete":
        (repo / path).unlink()
        (repo / "cargo-target/debug").mkdir(parents=True)
        (repo / "cargo-target/debug/out").write_text("output\n")
    else:
        (repo / path).write_text("new\n")
    if change == "stage":
        git("add", path)
    assert run_test(tool).returncode == 0
    answer = tool("commit-record", "HEAD")
    assert answer.returncode == 2, answer.stderr
    assert answer.stdout.startswith("none:")


@pytest.mark.parametrize("runs,args,code,prefix", [
    pytest.param([("k", 1, None)], ["HEAD"], 1, "FAIL ", id="clean-failure"),
    pytest.param([("k1", 0, None), ("k2", 1, None)], ["HEAD", "--key", "k1"], 0, "PASS ", id="key-filter-pass"),
    pytest.param([("k1", 0, None), ("k2", 1, None)], ["HEAD", "--key", "k2"], 1, "FAIL ", id="key-filter-fail"),
    pytest.param([("k1", 0, None), ("k2", 1, None)], ["HEAD"], 1, "FAIL ", id="any-failed-key"),
    pytest.param([("k", 1, None), ("k", 0, None)], ["HEAD", "--key", "k"], 0, "PASS ", id="newest-overrides-failure"),
    pytest.param([("k", 0, "integration")], ["HEAD"], 2, "none:", id="integration-record-does-not-count"),
    pytest.param([], ["no-such-commit"], 2, "none:", id="unresolvable-commit"),
])
def test_commit_record_answer(cli_repo, runs, args, code, prefix):
    _, _, tool, _ = cli_repo
    for key, result, group in runs:
        assert run_test(tool, key, result, group=group).returncode == result
    answer = tool("commit-record", *args)
    assert answer.returncode == code, answer.stderr
    assert answer.stdout.startswith(prefix)
    assert code == 2 or len(answer.stdout.splitlines()) == 1


@pytest.mark.parametrize("cached,dirty,head_code", [
    pytest.param(False, False, 2, id="record-belongs-to-original-commit"),
    pytest.param(True, False, 0, id="cached-answer-logs-at-new-commit"),
    pytest.param(True, True, 2, id="cached-answer-on-unclean-tree-not-logged"),
])
def test_record_at_a_later_commit(cli_repo, cached, dirty, head_code):
    repo, _, tool, git = cli_repo
    first = git("rev-parse", "HEAD")
    assert run_test(tool, cached=cached).returncode == 0
    git("commit", "--allow-empty", "-qm", "second")
    if dirty:
        # Package.resolved is outside the code hash, so the record still answers, but the tree is not clean.
        (repo / "Package.resolved").write_text("new\n")
    if cached:
        again = run_test(tool, cached=True)
        assert again.returncode == 0
        assert "already recorded" in again.stdout
        assert ("not logged as unit evidence" in again.stdout) == dirty
        # D513: the answer names the commit its record was logged at.
        assert dirty or f"at commit {git('rev-parse', 'HEAD')[:10]}" in again.stdout
    assert tool("commit-record", "HEAD").returncode == head_code
    assert tool("commit-record", first).stdout.startswith("PASS ")


@pytest.mark.parametrize("result", ["HUNG", "TIMEOUT"])
def test_unfinished_record_fails_status_and_cannot_answer_cache(cli_repo, result):
    repo, _, tool, _ = cli_repo
    assert run_test(tool).returncode == 0
    record_path = next(repo.glob(".test-record-*.json"))
    # Synthesize the outcome from a real record without waiting for a hung child.
    record_path.write_text(json.dumps(dict(json.loads(record_path.read_text()), result=result, exit=124)))
    assert tool("test-status").returncode == 1
    rerun = tool("test", "--cached", "--key", "k", "--", "sh", "-c", "echo ran; exit 0")
    assert rerun.returncode == 0, rerun.stderr
    assert "ran" in rerun.stdout.splitlines()


def test_clean_hung_commit_record_is_failure(cli_repo):
    repo, _, tool, git = cli_repo
    assert run_test(tool).returncode == 0
    log = repo / git("rev-parse", "--git-path", "zone-test-commits.jsonl")
    entry = json.loads(log.read_text().splitlines()[-1])
    assert (entry["clean"], entry["group"]) == (True, "unit")
    # Append a HUNG outcome by hand to exercise lookup without a real hung process.
    with log.open("a") as output:
        output.write(json.dumps(dict(entry, result="HUNG", exit=124)) + "\n")
    answer = tool("commit-record", "HEAD", "--key", "k")
    assert answer.returncode == 1, answer.stderr
    assert answer.stdout.startswith("HUNG ")
    assert len(answer.stdout.splitlines()) == 1


@pytest.mark.parametrize("case,clean,jj_workspace", [
    pytest.param("sparse-src", True, (), id="sparse-untouched-with-cargo-output"),
    pytest.param("sparse-merge", True, (), id="clean-sparse-two-parent-merge"),
    pytest.param("tracked-src", False, (), id="tracked-src"),
    pytest.param("untracked-src", False, (), id="untracked-src"),
    pytest.param("full-sparse", True, (), id="full-sparse-cargo-output"),
    pytest.param("full-sparse-tracked-cargo", False, (), id="full-sparse-tracked-cargo"),
    pytest.param("no-jj-config", False, (), id="missing-jj-config-falls-back-to-git"),
    pytest.param("full-sparse-record", True, (".test-record-8254c329a928.json",), id="tracked-root-record"),
    pytest.param("nested-record", True, ("src/sub/.test-record.json",), id="tracked-nested-record"),
    pytest.param("record-and-source", False, ("src/sub/.test-record.json",), id="tracked-record-and-source"),
], indirect=["jj_workspace"])
def test_jj_workspace_commit_evidence(jj_workspace, case, clean):
    ws, git, jj, tool = jj_workspace
    before = git(ws, "rev-parse", "HEAD")
    if case == "sparse-merge":
        (ws.parent / "wo").mkdir()
        (ws.parent / "wo" / "ws.json").write_text(json.dumps({"tree": str(ws), "v55_set": "S"}))
        jj(ws, "new", "main", "-m", "partner")
        (ws / "src/p.txt").write_text("partner\n")
        partner = jj(ws, "log", "-r", "@", "--no-graph", "-T", "commit_id")
        jj(ws, "new", "main", "-m", "own")
        own = jj(ws, "log", "-r", "@", "--no-graph", "-T", "commit_id")
        jj(ws, "new", own, partner)
        parents = jj(ws, "log", "-r", "@", "--no-graph", "-T", 'parents.map(|p| p.commit_id()).join("\\n")').splitlines()
        assert parents == [own, partner]
        assert "The working copy has no changes." in jj(ws, "status")
        assert git(ws, "rev-parse", "HEAD") == own
    if case.startswith("full-sparse"):
        jj(ws, "sparse", "set", "--add", ".")
    edits = {"tracked-src": "src/a.txt", "untracked-src": "src/new.txt", "full-sparse-tracked-cargo": "cargo-target/x",
             "record-and-source": "src/a.txt"}
    if case in edits:
        (ws / edits[case]).write_text("edited\n")
    if case == "full-sparse-record":
        (ws / ".test-record-8254c329a928.json").write_text('{"old": true}\n')
    if case in ("nested-record", "record-and-source"):
        (ws / "src/sub/.test-record.json").write_text('{"old": true}\n')
    no_config = case == "no-jj-config"
    args = ("test", "--cached", "--key", "k", "--", "sh", "-c", "exit 0")
    assert tool(*args, no_config=no_config).returncode == 0
    if case in ("full-sparse-record", "nested-record", "record-and-source"):
        assert json.loads((ws / ".test-record-8254c329a928.json").read_text())["clean"] == clean
    answer = tool(*args, no_config=no_config)
    assert answer.returncode == 0, answer.stderr
    assert ("not logged as unit evidence" in answer.stdout) != clean
    record = tool("commit-record", "HEAD", no_config=no_config)
    assert record.returncode == (0 if clean else 2), record.stdout + record.stderr
    assert not clean or record.stdout.startswith("PASS ")
    head = git(ws, "rev-parse", "HEAD")
    if case == "sparse-merge":
        assert head == parents[0]
    else:
        assert head == before == jj(ws, "--ignore-working-copy", "log", "-r", "@-", "--no-graph", "-T", "commit_id")
    assert not clean or head in record.stdout
