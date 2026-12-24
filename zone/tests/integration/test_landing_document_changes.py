# codechi:test zit
"""Pending review, queue position and index safety across a documentation change."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.testing.landing_folders import finished  # noqa: F401
from dan.landing.review import documents
from dan.paths.old_stored_names import OLD_STORED
from dan.testing.landing_review import review_case


@pytest.mark.parametrize("state", ["pending", "wrong-reviewer", "finished", "stale-entry", "missing-entry"])
def test_doc_fix_moves_only_current_pending_review(shared_files, monkeypatch, capsys, state):
    team, ports = review_case(shared_files)
    ports.session = "Coord-A" if state == "wrong-reviewer" else "Kong"
    rec = dict(wo="docs", tree="/tree", tip="old", files=["src/lib.rs"], stage2=[{"group": "unit"}])
    team.save_wo(rec)
    review = team.dir / "reviews/docs.json"
    row = dict(wo="docs", stage=3, state="land" if state == "finished" else "pending",
               tip="old", reviewers={"Kong": "pending"})
    ports.save_record(review, row)
    queue = team.dir / "queue/first.json"
    entry = dict(wo="docs", wos=["docs"], tip="other" if state == "stale-entry" else "old", integration="owed")
    if state != "missing-entry":
        ports.save_record(queue, entry)
    commit = Mock(return_value=("new", ["src/lib.rs", "new.md"], []))
    git = Mock()
    monkeypatch.setattr(documents, "doc_fix_commit", commit)
    monkeypatch.setattr(documents, "git", git)
    args = SimpleNamespace(wo="docs", message="Correct documentation")
    if state != "pending":
        with pytest.raises(SystemExit) as refused:
            documents.cmd_doc_fix(team, args, ports=ports)
        assert refused.value.code == 5
        assert team.wo("docs") == rec and json.loads(shared_files.read_text(review)) == row
        if state != "missing-entry":
            assert json.loads(shared_files.read_text(queue)) == entry
        commit.assert_not_called()
        git.assert_not_called()
        return

    documents.cmd_doc_fix(team, args, ports=ports)
    assert commit.call_args.args[2] == f"Correct documentation\n\nMade-By: {OLD_STORED.made_by} doc-fix\nDoc-fix-by: Kong\n"
    assert team.wo("docs") == dict(rec, tip="new", doc_fixes=["new"], files=["src/lib.rs", "new.md"])
    assert json.loads(shared_files.read_text(review)) == dict(row, tip="new")
    assert json.loads(shared_files.read_text(queue)) == dict(entry, tip="new")
    assert git.call_args_list == [call(ports, "/tree", "read-tree", "new"),
                                  call(ports, "/tree", "update-index", "-q", "--refresh")]
    text = capsys.readouterr().out
    assert "git -C /tree show new" in text and f"codeteam-land {team.manifest} reviewed docs" in text


@pytest.mark.parametrize("facts,reason", [
    ({"on_branch": False}, "not on its branch"),
    ({"head": "new"}, "not its reviewed tip"),
    ({"outside": ["B/x.md"]}, "outside its zone"),
    ({"unit_moves": ["tests/unit/test_y.py"]}, "moves tests into the unit group"),
    ({"code": ["src/lib.rs"]}, "reads these as code"),
    ({"code": ["tool.py"]}, "reads these as code"),
    ({"code": ["src/new.rs"]}, "reads these as code"),
])
def test_doc_refusal_preserves_index_and_branch(shared_files, monkeypatch, capsys, facts, reason):
    team, ports = review_case(shared_files)
    ports.child_env = dict
    ports.doc_fix_crew_refusal = lambda facts: None
    shared_files.ensure_folder(team.repo)
    shared_files.write_text(team.repo / "index", "original")
    detail = dict(wo="docs", branch="work", on_branch=True, head="old", tip="old", changed=["guide.md"],
                  outside=[], code=[]) | facts
    git, out = Mock(), Mock(return_value="index")
    monkeypatch.setattr(documents, "git", git)
    monkeypatch.setattr(documents, "out", out)
    monkeypatch.setattr(documents, "doc_fix_facts", Mock(return_value=("snapshot", detail)))
    with pytest.raises(SystemExit):
        documents.doc_fix_commit(team, {"tree": team.repo}, "docs", ports=ports)
    assert reason in capsys.readouterr().err
    assert shared_files.read_text(team.repo / "index") == "original"
    out.assert_called_once_with(ports, team.repo, "rev-parse", "--git-path", "index")
    git.assert_not_called()


@pytest.mark.parametrize("group", ["integration", "validation"])
def test_review_move_owes_only_integration(shared_files, group):
    team, ports = review_case(shared_files)
    team.zones = {"A": ["A"]}
    rec, entry = {"zone": "A", "no_build": "docs-only"}, {"zones": []}
    move = {"path": f"A/tests/{group}/test_x.py", "group": group}
    documents.doc_fix_owe_moves(team, rec, entry, [move], ports=ports)
    assert rec["moved_tests"] == [move]
    if group == "integration":
        assert entry == {"zones": ["A"], "files": [move["path"]], "integration": "owed"}
        assert rec["no_build"].endswith("in the integration step")
    else:
        assert entry == {"zones": []}
        assert rec["no_build"].endswith("at Stage 6")


@pytest.mark.parametrize("attributes,expected", [({"v55": True}, True), ({}, True), ({"v55": False}, False),
                                                  ({"v55": 1}, False)])
def test_doc_facts_exclude_moves_and_separate_crew_from_code(shared_files, monkeypatch, attributes, expected):
    team, ports = review_case(shared_files)
    del team.v55
    vars(team).update(attributes)
    paths = ["src/a.py", "tests/moved.py", "docs/design/SPEC-x.md", "roles/a.md", "rules/global.md"]
    move = {"path": "tests/moved.py", "group": "integration"}
    rec = {"tree": team.repo, "wo": "w", "branch": "work", "tip": "old"}
    ports.code_read_docs = lambda team, paths: [path for path in paths if path.startswith("roles/")]
    ports.doc_fix_crew_docs = lambda team, paths: [path for path in paths if path.startswith(("docs/design/", "rules/"))]
    monkeypatch.setattr(documents, "git", Mock(side_effect=[
        None, SimpleNamespace(stdout="snapshot"), SimpleNamespace(returncode=1),
        SimpleNamespace(stdout="refs/heads/work")]))
    monkeypatch.setattr(documents, "out", Mock(return_value="old"))
    monkeypatch.setattr(documents, "diff_code_files", Mock(return_value=(paths, paths[:2])))
    monkeypatch.setattr(documents, "diff_test_moves", Mock(return_value=([move], paths[:1])))
    monkeypatch.setattr(documents, "outside_walls", Mock(return_value=[]))
    written, facts = documents.doc_fix_facts(team, rec, {"GIT_INDEX_FILE": "scratch"}, ports=ports)
    assert written == "snapshot" and facts["on_branch"] and facts["v55"] is expected
    assert facts["code"] == ["src/a.py", "roles/a.md"] and facts["moves"] == [move]
    assert facts["crew"] == ["docs/design/SPEC-x.md", "rules/global.md"]


@pytest.mark.parametrize("code", [[], ["src/a.py"]])
def test_crew_refusal_follows_any_code_refusal(shared_files, monkeypatch, capsys, code):
    team, ports = review_case(shared_files)
    rec = dict(tree=team.repo, wo="w", branch="work", tip="old")
    facts = dict(rec, head="old", on_branch=True, changed=["SPEC.md", *code], outside=[], code=code)
    ports.child_env = dict
    ports.doc_fix_crew_refusal = lambda facts: "files left uncommitted: " + ", ".join(facts["changed"])
    monkeypatch.setattr(documents, "out", Mock(return_value="index"))
    monkeypatch.setattr(documents, "doc_fix_facts", Mock(return_value=("tree", facts)))
    with pytest.raises(SystemExit):
        documents.doc_fix_commit(team, rec, "message", ports=ports)
    reason = capsys.readouterr().err.strip()
    assert reason.endswith("files left uncommitted: " + ", ".join(facts["changed"]))
    assert reason.startswith("w: not comment- or doc-only") == bool(code)
