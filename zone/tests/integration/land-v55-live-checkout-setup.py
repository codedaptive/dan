"""Shared live-checkout fixture and LFS pointer setup for promotion tests."""
import hashlib
import importlib
import shlex
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
LFS_CONTENT = b"the stored object\n"


def lfs_pointer(content):
    return f"version https://git-lfs.github.com/spec/v1\noid sha256:{hashlib.sha256(content).hexdigest()}\nsize {len(content)}\n"


@pytest.fixture
def promoted_checkout(tmp_path, monkeypatch, request):
    cl = setup.land_module(monkeypatch, tmp_path, "cl_promote_moves_live_checkout")
    with setup.v55_team(tmp_path, cl, land_extra='orchestrator = "Skippy"\n') as team:
        repo = team.repo
        monkeypatch.setenv("CODETEAM_MANIFEST", str(team.manifest))
        monkeypatch.setattr(cl, "HERE", repo / "bin")
        config = tmp_path / "jj.toml"
        config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n')
        monkeypatch.setenv("JJ_CONFIG", str(config))
        for path in ("bin/codeteam-land", "v2/bin/codeteam2", "v2/codeteam2/loop.py"):
            file = repo / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("old\n")
        lfs_case = getattr(request, "param", None)
        if lfs_case == "buildq":
            (repo / "bin/codeteam-buildq").write_text("import codeteam_job_port\n")
            (repo / "share").mkdir(exist_ok=True)
            (repo / "share/codeteam_job_port.py").write_text("value = 'old'\n")
        elif lfs_case:
            (repo / ".gitattributes").write_text("*.bin filter=lfs diff=lfs merge=lfs -text\n")
            (repo / "app/asset.bin").write_text(lfs_pointer(LFS_CONTENT))
        setup.git_out(repo, "add", ".")
        setup.git_out(repo, "commit", "-qm", "old tools")
        old = setup.git_out(repo, "rev-parse", "HEAD")
        (repo / "v2/codeteam2/loop.py").write_text("new\n")
        if lfs_case == "base-changes-pointer":
            (repo / "app/asset.bin").write_text(lfs_pointer(b"different base object\n"))
        elif lfs_case == "buildq":
            (repo / "share/codeteam_job_port.py").write_text("value = 'new'\n")
        setup.git_out(repo, "add", ".")
        setup.git_out(repo, "commit", "-qm", "promoted tools")
        new = setup.git_out(repo, "rev-parse", "HEAD")

        def jj(*args):
            return subprocess.run(["jj", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()

        jj("git", "init", "--colocate")
        jj("new", old)
        if lfs_case == "unsmudged-pointer":
            pointer = tmp_path / "pointer"
            pointer.write_text(lfs_pointer(LFS_CONTENT))
            (repo / "app/asset.bin").write_bytes(LFS_CONTENT)
            setup.git_out(repo, "-c", f"filter.lfs.clean=cat {shlex.quote(str(pointer))}", "add", "app/asset.bin")
        team.notify = Mock()
        monkeypatch.setattr(cl.Team, "notify", Mock())
        monkeypatch.setattr(cl.os, "kill", Mock())
        real_run = subprocess.run
        starts = []

        def run(args, **kwargs):
            if Path(args[0]).name == "ps":
                return subprocess.CompletedProcess(args, 0, f"123 python3 {repo}/v2/bin/codeteam2 run {team.manifest}\n", "")
            if "ensure-loop" in args:
                starts.append((list(args), jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")))
                return subprocess.CompletedProcess(args, 0, "", "")
            return real_run(args, **kwargs)

        monkeypatch.setattr(cl.subprocess, "run", run)
        yield SimpleNamespace(cl=cl, team=team, repo=repo, old=old, new=new, jj=jj, starts=starts)
