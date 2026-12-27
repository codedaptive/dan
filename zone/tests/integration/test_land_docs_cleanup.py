# codechi:test zit
import json
from types import SimpleNamespace

import pytest

from dan.landing.cases.docs_cleanup_case import docs_cleanup_case
from dan.landing.documents import queue


@pytest.mark.parametrize("case", [
    "docs-done", "direct", "readback-fails", "failing-after-passing", "no-passing-run",
    "zit-not-holding", "uncommitted", "later-job", "uncontained-branch", "direct-cleanup-fails",
    "ccjin-passing", "ccjin-failing",
])
def test_docs_folder_cleanup(case, capsys, monkeypatch):
    built = docs_cleanup_case(case)
    ports, team, git, jobs = built.ports, built.team, built.git, built.jobs
    repo, base, published, wo, tree = built.repo, built.base, built.published, built.wo, built.tree
    direct = case in ("direct", "direct-cleanup-fails")
    if not direct:
        jobs.append_docs_job(team.root, "original", base, [], [])
    jobs.note_docs_land(team.root, "docs-squash", None if direct else 1, wo)
    if case == "later-job":
        later_wo = "docs-later"
        later_tree = team.root / "wo" / "orc" / later_wo
        ports.files.ensure_folder(later_tree)
        ports.files.write_text(later_tree / ".git", "worktree")
        git.add_worktree(repo, str(later_tree), base, branch=f"req/orc/{later_wo}")
        team.save_wo({"wo": later_wo, "zone": "orc", "workspace": later_wo, "tree": str(later_tree)})
        jobs.append_docs_job(team.root, "later-original", base, [], [])
        jobs.note_docs_land(team.root, "later-squash", 2, later_wo)
        jobs.record_docs_landed(team.root, "later-squash", published)
    if direct:
        rec = {"zone": f"docs:{wo}", "change_id": "docs-squash", "commit": published, "changed": []}
        with monkeypatch.context() as patch:
            if case == "direct-cleanup-fails":
                read_text = ports.files.read_text

                def unreadable_after_landed(path, **kwargs):
                    text = read_text(path, **kwargs)
                    if path == team.root / "land" / "docs-landed.jsonl" and any(
                        json.loads(line).get("squash") == "docs-squash" for line in text.splitlines()
                    ):
                        raise RuntimeError("folders unreadable")
                    return text

                patch.setattr(ports.files, "read_text", unreadable_after_landed)
            queue.queue_docs_job(ports, team, rec, published, {"wos": [wo]}, team.repo)
    else:
        jobs.record_docs_landed(team.root, "docs-squash", published)
        if case == "readback-fails":
            read_remote = git.remote_refs
            reads = []

            def remote_refs(*args, **kwargs):
                reads.append(None)
                return read_remote(*args, **kwargs) if len(reads) == 1 else {"refs/heads/zone/2.x/orc": "wrong"}

            git.remote_refs = remote_refs
        queue.cmd_docs_done(ports, team, SimpleNamespace(id=1))
        assert [job["id"] for job in jobs.pending_docs_jobs(team.root)] == ([2] if case == "later-job" else [])

    live = team.wo_file(wo)
    retired = live.with_suffix(".retired.json")
    if case == "later-job":
        assert ports.files.exists(later_tree)
        assert ports.files.exists(team.wo_file(later_wo))
        assert not any(line.startswith(f"kept {later_wo}:") for line in capsys.readouterr().err.splitlines())
    if case == "direct-cleanup-fails":
        assert ports.files.exists(tree)
        assert ports.files.exists(live)
        assert not ports.files.exists(retired)
        assert any(row["squash"] == "docs-squash" for row in jobs.docs_landed(team.root))
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        assert "docs-squash" in lines[0]
        assert "folders unreadable" in lines[0]
        assert "not queued" not in lines[0]
    elif case in ("readback-fails", "no-passing-run", "zit-not-holding", "uncommitted", "ccjin-failing"):
        assert ports.files.exists(tree)
        assert ports.files.exists(live)
        assert not ports.files.exists(retired)
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        assert lines[0].startswith(f"kept {wo}: ")
        assert lines[0].endswith(f"; folder-remove {wo} removes it")
    else:
        assert not ports.files.exists(tree)
        assert not ports.files.exists(live)
        assert json.loads(ports.files.read_text(retired))["removed_by"] == ("publish" if case == "direct" else "docs-done")
        ref = f"refs/heads/req/orc/{wo}"
        if case == "uncontained-branch":
            assert not git.refs(repo, (ref,)).get(ref)
            assert capsys.readouterr().err == ""
            assert git.refs(repo, (f"refs/wuji/dropped/{wo}",)).get(f"refs/wuji/dropped/{wo}")
        else:
            assert git.refs(repo, (ref,)).get(ref) == base
