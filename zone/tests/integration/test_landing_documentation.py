# codechi:test zit
"""Document policy and squash trailers, independent of the landing entry."""

import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.documents.squash import cmd_docs_land, request_squash_ref
from dan.model.errors import JjError
from dan.model.process import Result
from dan.landing.approval.squash import with_doc_levels
from dan.landing.landing.documentation import code_read_docs, doc_fix_crew_docs, doc_fix_crew_refusal
from dan.testing.landing_folders import folder_case
from tests.unit.landing_cases import landing_case  # noqa: F401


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
    "config, paths, expected",
    [
        pytest.param(
            {},
            [
                "roles/zone.md",
                "docs/design/SPEC-x.md",
                "rules/global.md",
                "README.md",
                "docs/guide.md",
                "bin/x.py",
                "rules/check.py",
            ],
            ["docs/design/SPEC-x.md", "rules/global.md"],
            id="defaults",
        ),
        pytest.param(
            {"code_read_docs": []},
            [
                "roles/zone.md",
                "docs/design/SPEC-x.md",
                "rules/global.md",
                "README.md",
                "docs/guide.md",
                "bin/x.py",
                "rules/check.py",
            ],
            ["docs/design/SPEC-x.md", "rules/global.md"],
            id="empty-prefixes",
        ),
        pytest.param(
            {"code_read_docs": []},
            ["rulesets/a.md", "docs/designs/a.md", "docs/design-notes.md", "rules.md"],
            [],
            id="whole-folders",
        ),
        pytest.param(
            {"code_read_docs": ["docs/design/"]}, ["docs/design/a.md", "rules/b.md"], ["rules/b.md"], id="code-read"
        ),
        pytest.param(
            {},
            ["rules/b.md", "docs/design/a.md", "rules/b.md", "docs/design/a.md"],
            ["rules/b.md", "docs/design/a.md"],
            id="duplicates",
        ),
        pytest.param(
            {"code_read_docs": ["prompts/"], "docs_only_suffixes": [".txt"]},
            ["roles/a.txt", "prompts/a.txt", "docs/design/a.md", "rules/b.txt"],
            ["rules/b.txt"],
            id="configured-suffix",
        ),
    ],
)
def test_doc_fix_crew_docs(config, paths, expected):
    assert doc_fix_crew_docs(team_with(config), paths) == expected


@pytest.mark.parametrize("facts", [{"wo": "wo-example"}, {"wo": "wo-example", "crew": []}])
def test_no_crew_documents_have_no_refusal(facts):
    assert doc_fix_crew_refusal(facts) is None


def test_crew_refusal_gives_fix_forward_instructions_and_lists_paths():
    facts = {"wo": "wo-example", "crew": ["docs/design/SPEC-x.md", "rules/global.md"], "v55": True}
    reason = doc_fix_crew_refusal(facts)
    for token in (
        "wo-example",
        "SPEC v5.5:119",
        "`finding`",
        "not a finding now",
        "docs/design/SPEC-x.md",
        "rules/global.md",
        "the work order does not go back for them",
        "a fix-forward for the file's owner",
    ):
        assert token in reason
    assert "file it with `finding` after the work order is published" in reason
    assert "file them as findings" not in reason


@pytest.mark.parametrize("version", [{}, {"v55": False}], ids=["missing", "false"])
def test_v54_crew_refusal_gives_fix_forward_after_landing(version):
    facts = {"wo": "wo-example", "crew": ["docs/design/SPEC-x.md"], **version}
    reason = doc_fix_crew_refusal(facts)
    for token in (
        "wo-example",
        "SPEC v5.4:61",
        "`finding`",
        "docs/design/SPEC-x.md",
        "the work order does not go back for them",
    ):
        assert token in reason
    assert "file it with `finding` once the work order has landed:" in reason
    assert "is published" not in reason


def test_crew_refusal_names_all_uncommitted_files_and_retry_instructions():
    facts = {
        "wo": "wo-example",
        "crew": ["docs/design/SPEC-x.md", "rules/global.md"],
        "changed": [
            "zone/docs/INTERFACE.md",
            "docs/design/SPEC-x.md",
            "MANUAL-zones.md",
            "rules/global.md",
        ],
    }
    reason = doc_fix_crew_refusal(facts)
    assert reason is not None
    assert "\n  zone/docs/INTERFACE.md" in reason
    assert "\n  MANUAL-zones.md" in reason
    assert reason[reason.index("left uncommitted") :].splitlines()[1:] == [
        "  docs/design/SPEC-x.md",
        "  rules/global.md",
        "  zone/docs/INTERFACE.md",
        "  MANUAL-zones.md",
        "Kong: revert the spec or rule edits (never yours to fix) and run doc-fix again for the rest.",
    ]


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


@pytest.mark.parametrize("approved, expected_exit", [(True, None), (False, 5)], ids=["approved", "refused"])
def test_cmd_docs_land_uses_registered_request(landing_case, monkeypatch, approved, expected_exit):
    ports, team = landing_case
    ports.proc.programs["git"] = lambda call: (0, Result({"merge-base": 1, "update-ref": 0}[call.argv[1]]))
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107", "zone_boundary": "base"})
    calls = []

    def wuji(args, repo):
        calls.append(args)
        if args[3] != "rwt-docs-follow-107":
            raise JjError(f"ccwuji squash refused: orc/{args[3]} is not a request of zone orc")
        return {"change_id": "change-1", "commit": "commit-1"}

    ports.workflow = SimpleNamespace(codeteam_ccwuji=wuji, zit_lock=lambda *args: nullcontext())
    ports.commit_header = Mock(return_value=(["parent"], ["Wuji-Squash-Of: source"]))
    ports.history_git = Mock(side_effect=[SimpleNamespace(stdout=""), SimpleNamespace(stdout="docs: follow squash x\n")])
    monkeypatch.setattr(ports.git_history, "merge_bases", lambda *a, **k: ["base"], raising=False)
    ports.docs_seat_squash = Mock(return_value=approved)
    ports.output = Mock()
    docs = Mock()
    ports.docs_queue = lambda: docs
    exit_code = None
    try:
        cmd_docs_land(ports, team, SimpleNamespace(wo="docs-follow-107", job=7))
    except SystemExit as exc:
        exit_code = exc.code

    expected_calls = [["squash", "orc", "--only", "rwt-docs-follow-107", "--message=docs: land docs-follow-107"]]
    if not approved:
        expected_calls.append(["withdraw", "orc", "--only", "rwt-docs-follow-107"])
        record = json.loads(ports.files.read_text(team.dir / "withdrawn" / "change-1.json"))
        assert (record["zone"], record["commit_id"]) == ("docs:docs-follow-107", "commit-1")
    assert calls == expected_calls
    assert exit_code == expected_exit
    assert ports.docs_seat_squash.call_args.args[1] == "docs:docs-follow-107"
    assert docs.note_docs_land.call_args_list == [call(team.root, "change-1", 7)]


def test_request_squash_ref_finds_registered_request(landing_case):
    ports, team = landing_case
    ports.history_git = Mock(side_effect=[
        SimpleNamespace(stdout="refs/wuji/request-squash/orc/rwt-docs-follow-107 commit-1\n"),
        SimpleNamespace(stdout="change-1\n"),
    ])
    assert request_squash_ref(ports, team, "docs:docs-follow-107") == ("orc", "commit-1", "change-1")
