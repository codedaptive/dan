# codechi:test zit
"""Document policy and squash trailers, independent of the landing entry."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.approval.squash import with_doc_levels
from dan.landing.documents import docs_land
from dan.landing.documents.docs_land import cmd_docs_land
from dan.landing.landing.documentation import code_read_docs
from dan.testing.landing_folders import folder_case


def team_with(config):
    team = RequestTeam(folder_case())
    team.m["land"] = config
    return team


@pytest.mark.parametrize(
    "config, paths, expected",
    [
        pytest.param(
            {},
            ["roles/z.md", "docs/design/SPEC.md", "roles/render.py", "README.md", "roles/a.md"],
            ["roles/z.md", "roles/a.md"],
            id="defaults",
        ),
        pytest.param(
            {"code_read_docs": ["prompts/"]}, ["roles/a.md", "prompts/a.md"], ["prompts/a.md"], id="prefix"
        ),
        pytest.param({"code_read_docs": []}, ["roles/a.md"], [], id="empty-prefix"),
        pytest.param({"docs_only_suffixes": [".txt"]}, ["roles/a.md", "roles/a.txt"], ["roles/a.txt"], id="suffix"),
    ],
)
def test_code_read_docs(config, paths, expected):
    assert code_read_docs(team_with(config), paths) == expected


@pytest.mark.parametrize(
    "message, members, changed, expected",
    [
        pytest.param(
            "land the thing",
            "fix a\n\nDoc-Level: docs/A.md minor\nfix b\n\nDoc-Level: docs/A.md major\n",
            {"docs/A.md"},
            "land the thing\n\nDoc-Level: docs/A.md major",
            id="highest-level-for-one-document",
        ),
        pytest.param(
            "land the thing",
            "one\n\nDoc-Level: docs/A.md minor\ntwo\n\nDoc-Level: docs/B.md patch\n",
            {"docs/A.md", "docs/B.md"},
            "land the thing\n\nDoc-Level: docs/A.md minor\nDoc-Level: docs/B.md patch",
            id="levels-for-two-documents",
        ),
        pytest.param(
            "squash zone/app\n\nDoc-Level: docs/A.md major",
            "x\n\nDoc-Level: docs/A.md minor\n",
            {"docs/A.md"},
            "squash zone/app\n\nDoc-Level: docs/A.md major",
            id="message-already-states-highest",
        ),
        pytest.param(
            "land the thing",
            "fix\n\nDoc-Level: docs/B.md major\n",
            {"docs/A.md"},
            "land the thing",
            id="untouched-member-document-not-added",
        ),
        pytest.param(
            "land the thing\n\nDoc-Level: docs/B.md minor",
            "x\n",
            {"docs/A.md"},
            "land the thing",
            id="untouched-message-document-dropped",
        ),
    ],
)
def test_with_doc_levels(message, members, changed, expected):
    assert with_doc_levels(message, members, changed) == expected


def test_next_and_done(landing_case):
    from dan.landing.documents.jobs import DocumentationJobs

    ports, team = landing_case
    jobs = DocumentationJobs(ports.files, ports.clock)
    assert jobs.docs_next(team.root) is None
    for change, requests, files in [("A", ["1", "2"], ["b", "a"]), ("B", ["2", "3"], ["a", "b"]), ("C", [], ["a"])]:
        jobs.append_docs_job(team.root, change, "tip", requests, files)
    item = jobs.docs_next(team.root)
    assert (item["id"], item["requests"], item["squash"], item["files"]) == (
        2,
        ["1", "2", "3"],
        ["A", "B"],
        ["a", "b"],
    )
    assert item["jobs"][0]["time"] == "1970-01-01T00:01:40Z"
    jobs.docs_done(team.root, 2)
    jobs.docs_done(team.root, 1)
    assert jobs.docs_next(team.root)["squash"] == ["C"]
    with pytest.raises(ValueError):
        jobs.docs_done(team.root, 4)


@pytest.mark.parametrize(
    "done, expected",
    [
        pytest.param(
            True,
            {"kind": "fix", "id": 2, "commit": "c-review", "report": "review.md",
             "squash": [], "requests": [], "files": []},
            id="job-after-fix",
        ),
        pytest.param(
            False,
            {"id": 1, "squash": ["A"], "requests": [], "files": ["a"]},
            id="run-stops-at-fix",
        ),
    ],
)
def test_docs_next_stops_at_fix(landing_case, done, expected):
    from dan.landing.documents.jobs import DocumentationJobs

    ports, team = landing_case
    jobs = DocumentationJobs(ports.files, ports.clock)
    path = team.root / "review.md"
    ports.files.write_text(path, "details\nFIX\n")
    jobs.append_docs_job(team.root, "A", "tip", [], ["a"])
    jobs.record_docs_review(team.root, "c-review", path)
    jobs.append_docs_job(team.root, "B", "tip", [], ["a"])
    if done:
        jobs.docs_done(team.root, 1)
        expected = {**expected, "report": str(team.root / expected["report"])}
    item = jobs.docs_next(team.root)
    assert {key: item[key] for key in expected} == expected


@pytest.mark.parametrize("verdict", ["GOOD", "FIX", "unknown"])
def test_review_job(landing_case, verdict):
    from dan.landing.documents.jobs import DocumentationJobs

    ports, team = landing_case
    jobs = DocumentationJobs(ports.files, ports.clock)
    path = team.root / "review.md"
    ports.files.write_text(path, "details\n" + verdict + "\n\n")
    if verdict == "unknown":
        with pytest.raises(ValueError):
            jobs.record_docs_review(team.root, "tip", path)
        assert not ports.files.exists(team.dir / "docs-review.jsonl")
    else:
        assert jobs.record_docs_review(team.root, "tip", path) == (1 if verdict == "FIX" else None)
        item = jobs.docs_next(team.root)
        assert (item["kind"] == "fix" and item["report"] == str(path)) if verdict == "FIX" else item is None


@pytest.mark.parametrize("note_fails", [False, True], ids=["noted-before-approval", "note-fails"])
def test_cmd_docs_land_notes_job(landing_case, monkeypatch, note_fails):
    ports, team = landing_case
    team.m["land"] = {"enabled": True}
    team.save_wo({"wo": "docs-follow-107", "zone": "orc"})
    ports.workflow = SimpleNamespace(
        zit_lock=Mock(return_value=nullcontext()),
        codeteam_ccwuji=Mock(return_value={"change_id": "change-1", "commit": "commit-1"}),
    )
    ports.commit_header = Mock(return_value=(["base", "source"], []))
    ports.history_git = Mock(side_effect=[SimpleNamespace(stdout=""), SimpleNamespace(stdout="docs: follow squash x\n")])
    ports.output, ports.error = Mock(), Mock()
    docs = Mock()
    ports.docs_queue = Mock(return_value=docs)
    approve = Mock()
    monkeypatch.setattr(docs_land, "docs_seat_refusal", Mock(return_value=None))
    monkeypatch.setattr(docs_land, "approve_docs_seat", approve)
    events = Mock()
    events.attach_mock(docs.note_docs_land, "note")
    events.attach_mock(approve, "approve")
    if note_fails:
        docs.note_docs_land.side_effect = RuntimeError("note failed")

    cmd_docs_land(ports, team, SimpleNamespace(wo="docs-follow-107", job=7))

    assert docs.note_docs_land.call_args_list == [call(team.root, "change-1", 7, "docs-follow-107")]
    assert [entry[0] for entry in events.mock_calls] == ["note", "approve"]
    approve.assert_called_once()
    if note_fails:
        ports.error.assert_called_once()
        assert "note failed" in ports.error.call_args.args[0]
        assert len(ports.error.call_args.args[0].splitlines()) == 1
    else:
        ports.error.assert_not_called()
