# codechi:test zit
"""Publication, names and the verdict boundary on the in-memory review disk."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review import findings, idle
from dan.model.process import Result
from dan.paths.lane import safe
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case


def test_review_stem(shared_files):
    team, _ = review_case(shared_files)
    name = "a/b ü.c-d_e"
    assert safe(name) == "a_b__.c-d_e"
    assert findings.findings_path(team, name) == team.dir / "findings/a_b__.c-d_e.json"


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


@pytest.mark.parametrize("tracked,nested", [(False, False), (True, False), (False, True)],
                         ids=["untracked", "tracked", "nested"])
def test_clean_only_past_idle_limit(shared_files, capsys, tracked, nested):
    team, ports = review_case(shared_files)
    ports.here = team.root / "bin"
    ports.child_env = lambda **changes: {"MAKEFILES": "/other/zone/zone.mk", "CODETEAM_HOME": "/other",
                                         "KEEP": "1", **changes}
    shared_files.ensure_folder(team.repo / "target")
    shared_files.write_text(team.repo / "target/source", "source")
    ports.proc.programs["git"] = lambda job: (0, Result(0,
        str(team.repo.parent if nested else team.repo).encode() if "--show-toplevel" in job.argv else
        b"Target/source\0" if tracked and "ls-files" in job.argv and "-z" in job.argv
        and job.argv[-1] == ":(icase)target" else b""))
    jobs = []
    ports.proc.programs["make"] = lambda job: (jobs.append(job) or 0, Result(1))
    ports.clock.sleep(60)
    assert not idle._clean_idle_make(team.repo, 0, 60, ports=ports)
    ports.clock.sleep(1)
    cleaned = idle._clean_idle_make(team.repo, 0, 60, ports=ports)
    assert len(jobs) == (0 if tracked or nested else 1)
    assert cleaned is (not tracked and not nested)
    if nested:
        assert str(team.repo) in capsys.readouterr().out
    if jobs:
        assert jobs[0].argv == ("make", "--no-print-directory", "-C", str(team.repo),
                                "-f", str(team.root / "zone/zone.mk"), "zone-clean")
        assert jobs[0].cwd == str(team.repo)
        assert jobs[0].env == {"KEEP": "1"}


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, findings, 'now', 'save_record')
    isolate(monkeypatch, idle, 'git', 'now')
