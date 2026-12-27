import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from dan.fakes.ccjin import FakeJin
from dan.fakes.team import RequestTeam
from dan.landing.documents.jobs import DocumentationJobs
from dan.landing.folders import zit as zit_gate
from dan.model.errors import JjError
from dan.model.jin import Proof
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


def docs_cleanup_case(case):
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
    tree = _request_folder(ports, team, git, repo, case, wo, base, zit)
    _tool_checkout(ports, git)
    _folder_removal(ports, team, git, repo, case)
    ports.commit_header = lambda folder, commit: ([base, source], [])
    ports.history_git = lambda args, folder: SimpleNamespace(stdout="\n".join(
        row.message.splitlines()[0] for row in git.log(str(folder), (source,), exclude=(base,))
    ))
    ports.error = lambda message: print(message, file=sys.stderr)
    jobs = DocumentationJobs(ports.files, ports.clock)
    ports.docs_queue = lambda: jobs
    return SimpleNamespace(ports=ports, team=team, git=git, repo=repo, base=base, published=published, wo=wo,
                           tree=tree, jobs=jobs)


def _request_folder(ports, team, git, repo, case, wo, base, zit):
    tree = team.root / "wo" / "orc" / wo
    ports.files.ensure_folder(tree)
    ports.files.write_text(tree / ".git", "worktree")
    tip = git.commit_tree(repo, git.write_tree(repo), (), "unique") if case == "uncontained-branch" else base
    git.add_worktree(repo, str(tree), tip, branch=f"req/orc/{wo}")
    team.save_wo({"wo": wo, "zone": "orc", "workspace": wo, "tree": str(tree)})
    if case in ("ccjin-passing", "ccjin-failing"):
        _ccjin_zit_row(ports, team, git, case)
    else:
        team.log({"zit": "zone/orc", "passed": case != "no-passing-run",
                  "commit": base if case == "zit-not-holding" else zit})
    if case == "failing-after-passing":
        team.log({"zit": "zone/orc", "passed": False, "commit": zit})
    if case == "uncommitted":
        git.working(str(tree)).files["unsaved"] = b"work"
    return tree


def _ccjin_zit_row(ports, team, git, case):
    team.m["land"]["jin"] = 2
    team.m["env"] = {"TMPDIR": "/tmp"}
    ports.here = Path("/tool/bin")
    ports.history_report = lambda args, folder: SimpleNamespace(stdout=git.resolve(str(folder), args[-1]))
    proof = Proof(exit=0 if case == "ccjin-passing" else 1, inventory=0, answered=0, ran=0, remaining=0, tests=[],
                  refusal=None, findings=[], feedback=[])
    ports.jin = FakeJin(ports.clock, {})
    ports.jin.prove = lambda root, **_: proof
    zit_gate._gate(ports, team, team.repo, "orc", (None, ()), {})


def _tool_checkout(ports, git):
    ports.here = Path("/tool/bin")
    ports.files.ensure_folder("/tool/zone")
    ports.files.write_text("/tool/zone/zone.mk", "")
    ports.find_tool = lambda _: (None, [])
    ports.zone_tool = lambda: type("Tool", (), {"review_findings": lambda self, tree: []})()
    ports.proc.programs["make"] = lambda _: (0, Result(0))

    def git_command(inv):
        if "status" in inv.argv:
            status = git.status(str(inv.cwd))
            return 0, Result(0, b"".join(f"{code} {name}\0".encode() for name, code in status.items()))
        return 0, Result(0, str(inv.cwd).encode())

    ports.proc.programs["git"] = git_command


def _folder_removal(ports, team, git, repo, case):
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
