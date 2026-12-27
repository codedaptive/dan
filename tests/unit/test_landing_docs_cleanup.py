# codechi:test zit
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.documents import queue
from dan.landing.documents.jobs import DocumentationJobs
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("case", [
    "docs-done", "direct", "readback-fails", "failing-after-passing", "no-passing-run",
    "zit-not-holding", "uncommitted", "later-job", "uncontained-branch",
])
def test_docs_folder_cleanup(case, capsys):
    ports = folder_case(now=lambda: "now", security_findings=lambda _: [])
    team = RequestTeam(ports)
    team.m["land"] = {"enabled": True, "zone_remote": "/remote"}
    git = ports.git_history
    repo = str(team.repo)
    git.init(repo)
    git.init("/remote")
    base = git.commit(repo, "base", allow_empty=True)
    source = git.commit(repo, "docs: follow squash original", allow_empty=True)
    published = git.commit(repo, "published docs", allow_empty=True)
    zit = git.commit(repo, "zone tested", allow_empty=True)
    wo = "docs-follow"
    tree = team.root / "wo" / "orc" / wo
    ports.files.ensure_folder(tree)
    ports.files.write_text(tree / ".git", "worktree")
    tip = git.commit_tree(repo, git.write_tree(repo), (), "unique") if case == "uncontained-branch" else base
    git.add_worktree(repo, str(tree), tip, branch=f"req/orc/{wo}")
    team.save_wo({"wo": wo, "zone": "orc", "workspace": wo, "tree": str(tree)})
    team.log({"zit": "zone/orc", "passed": case != "no-passing-run",
              "commit": base if case == "zit-not-holding" else zit})
    if case == "failing-after-passing":
        team.log({"zit": "zone/orc", "passed": False, "commit": zit})
    if case == "uncommitted":
        git.working(str(tree)).files["unsaved"] = b"work"
    ports.here = Path("/tool/bin")
    ports.files.ensure_folder("/tool/zone")
    ports.files.write_text("/tool/zone/zone.mk", "CLEAN_DIRS ?= cargo-target\n")
    ports.find_tool = lambda _: (None, [])
    ports.zone_tool = lambda: type("Tool", (), {"review_findings": lambda self, tree: []})()
    ports.proc.programs["make"] = lambda _: (0, Result(0))

    def git_command(inv):
        if "status" in inv.argv:
            status = git.status(str(inv.cwd))
            return 0, Result(0, b"".join(f"{code} {name}\0".encode() for name, code in status.items()))
        return 0, Result(0, str(inv.cwd).encode())

    ports.proc.programs["git"] = git_command

    def remove_folder(_, workspace):
        if case == "uncontained-branch":
            raise JjError(f"branch req/orc/{workspace} is not contained in zone/orc")
        folder = team.root / "wo" / "orc" / workspace
        git.remove_worktree(repo, str(folder), force=1)
        ports.files.remove_tree(folder)

    def drop_folder(_, folder, *, drop):
        assert drop is True
        ref = f"refs/heads/req/orc/{Path(folder).name}"
        git.update_ref(repo, f"refs/wuji/dropped/{Path(folder).name}", git.refs(repo, (ref,))[ref])
        git.remove_worktree(repo, str(folder), force=1)
        git.delete_branch(repo, f"req/orc/{Path(folder).name}")
        ports.files.remove_tree(folder)

    ports.history.remove_folder = Mock(side_effect=remove_folder)
    ports.history.wuji.remove = Mock(side_effect=drop_folder)
    ports.commit_header = lambda folder, commit: ([base, source], [])
    ports.history_git = lambda args, folder: SimpleNamespace(stdout="\n".join(
        row.message.splitlines()[0] for row in git.log(str(folder), (source,), exclude=(base,))
    ))
    ports.error = lambda message: print(message, file=sys.stderr)
    jobs = DocumentationJobs(ports.files, ports.clock)
    ports.docs_queue = lambda: jobs
    if case != "direct":
        jobs.append_docs_job(team.root, "original", base, [], [])
    jobs.note_docs_land(team.root, "docs-squash", None if case == "direct" else 1, wo)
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
    if case == "direct":
        rec = {"zone": f"docs:{wo}", "change_id": "docs-squash", "commit": published, "changed": []}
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
    if case in ("readback-fails", "no-passing-run", "zit-not-holding", "uncommitted"):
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
        assert not git.refs(repo, (ref,)).get(ref)
        if case == "uncontained-branch":
            assert capsys.readouterr().err == ""
            assert git.refs(repo, (f"refs/wuji/dropped/{wo}",)).get(f"refs/wuji/dropped/{wo}")
