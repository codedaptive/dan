# codechi:test zit
"""Publication, names and the verdict boundary on the in-memory review disk."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review import documents, findings, idle, records
from dan.model.process import Result
from dan.paths.lane import safe
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case


def test_review_stem(shared_files):
    team, _ = review_case(shared_files)
    name = "a/b ü.c-d_e"
    assert safe(name) == "a_b__.c-d_e"
    path = team.dir / "reviews/a_b__.c-d_e.json"
    assert records.review_path(team, name) == path


def test_finding_lock_and_replace(shared_files):
    team, ports = review_case(shared_files)
    folder = team.dir / "findings"
    target = folder / "f.json"
    shared_files.write_text(target, "[]")
    original = shared_files.info(target).inode
    with pytest.raises(RuntimeError, match="stop"), findings.FindingsLock(team, ports=ports):
        assert shared_files.lock(folder / ".lock", timeout=0) is None
        findings.save_findings(team, "f", [{"id": "f#1"}], ports=ports)
        raise RuntimeError("stop")
    token = shared_files.lock(folder / ".lock", timeout=0)
    assert token is not None
    shared_files.unlock(token)
    assert shared_files.info(target).inode != original
    assert shared_files.read_text(target) == '[\n {\n  "id": "f#1"\n }\n]\n'
    assert not shared_files.exists(folder / ".f.json.tmp")


def test_doc_refusal_discards_scratch_index(shared_files, monkeypatch):
    team, ports = review_case(shared_files)
    ports.doc_fix_crew_refusal = lambda facts: None
    ports.out = Mock(return_value="index")
    ports.child_env = dict
    shared_files.ensure_folder(team.repo)
    shared_files.write_text(team.repo / "index", "base")
    seen = []

    def stage(team, rec, env, *, ports):
        index = env["GIT_INDEX_FILE"]
        assert shared_files.read_text(index) == "base"
        shared_files.write_text(index, "staged")
        seen.append(index)
        return "tree", {"wo": "w", "branch": "b", "on_branch": False}

    monkeypatch.setattr(documents, "doc_fix_facts", stage)
    with pytest.raises(SystemExit) as refused:
        documents.doc_fix_commit(team, {"tree": team.repo}, "docs", ports=ports)
    assert refused.value.code == 5
    assert len(seen) == 1 and not shared_files.exists(seen[0])
    assert shared_files.read_text(team.repo / "index") == "base"
    assert ports.out.call_count == 1


def test_non_git_tree_is_reported_once(shared_files):
    team, ports = review_case(shared_files)
    team.m["seats"] = {"orchestrator": "Orc-Dan2x"}
    tree = team.root / "trees/r37-test-kinds"
    shared_files.ensure_folder(tree / ".codegraph")
    rec = {"wo": "r37-test-kinds", "tree": str(tree)}
    team.save_wo(rec)
    team.save_wo = Mock(wraps=team.save_wo)
    ports.now = lambda: "T1"
    ports.git = Mock(return_value=SimpleNamespace(returncode=128, stdout="", stderr="fatal: not a git repository"))
    idle.clean_idle(team, ports=ports)
    idle.clean_idle(team, ports=ports)
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == ("Orc-Dan2x", "NOTE")
    assert "r37-test-kinds" in text and "not a git work tree" in text and "not a git repository" in text
    team.save_wo.assert_called_once_with(dict(rec, not_a_git_tree="T1"))
    assert all(call.args[1:3] == ("log", "-1") for call in ports.git.call_args_list)


@pytest.mark.parametrize("tracked", [False, True], ids=["untracked", "tracked"])
def test_clean_only_past_idle_limit(shared_files, tracked):
    team, ports = review_case(shared_files)
    ports.clean_dirs = lambda: ['target']
    ports.here = team.root / "bin"
    ports.child_env = lambda **changes: {"MAKEFILES": "/other/zone/zone.mk", "CODETEAM_HOME": "/other",
                                         "KEEP": "1", **changes}
    shared_files.ensure_folder(team.repo / "target")
    shared_files.write_text(team.repo / "target/source", "source")
    ports.proc.programs["git"] = lambda job: (0, Result(0, b"target/source\n" if tracked and "ls-files" in job.argv else b""))
    jobs = []
    ports.proc.programs["make"] = lambda job: (jobs.append(job) or 0, Result(1))
    ports.clock.sleep(60)
    assert not idle._clean_idle_make(team.repo, 0, 60, ports=ports)
    ports.clock.sleep(1)
    assert idle._clean_idle_make(team.repo, 0, 60, ports=ports) is not tracked
    assert len(jobs) == (0 if tracked else 1)
    if jobs:
        assert jobs[0].argv == ("make", "--no-print-directory", "-C", str(team.repo),
                                "-f", str(team.root / "zone/zone.mk"), "zone-clean")
        assert jobs[0].cwd == str(team.repo)
        assert jobs[0].env == {"KEEP": "1"}


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, documents, 'entry_path', 'git', 'out', 'save_record')
    isolate(monkeypatch, findings, 'now', 'save_record')
    isolate(monkeypatch, idle, 'clean_dirs', 'git', 'now')
