# codechi:test zit
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import dan.landing.folders.docs_close as docs_close
from dan.failures.parse_fault_line import parse_fault_line
from dan.landing.folders.docs_close_command import cmd_docs_close
from dan.landing.positions.accept import accepted_publications
from dan.landing.review.publications import published_rows
from dan.model.errors import GitError
from dan.paths.env_prefix import env_prefix
from dan.paths.fault_log import fault_log_path
from dan.program.landing import open_landing


@pytest.fixture
def docs_close_case(tmp_path, monkeypatch):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                       "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
                       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}.items():
        monkeypatch.setenv(key, value)

    def git(cwd, *args):
        return subprocess.run(["git", *map(str, args)], cwd=cwd, check=True,
                              capture_output=True, text=True).stdout.strip()

    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "develop-1.x")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "docs").mkdir()
    (repo / "docs/base").write_text("base\n")
    git(repo, "add", "docs/base")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--bare", remote)
    git(repo, "remote", "add", "backup", "ssh://checkpoints.invalid/backup.git")
    git(repo, "config", f"url.{remote}.insteadOf", "ssh://checkpoints.invalid/backup.git")
    git(repo, "push", "backup", f"{base}:refs/heads/develop-1.x")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "develop-1.x"\n'
                        'heads_remote = "backup"\n[land]\nenabled = true\nv55 = true\n'
                        'jin = 0\n[[lanes]]\nname = "orc"\npath = "docs"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.home = tmp_path / "home"
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "develop-1.x", "integration", team.zones)
    ports.history.wuji.zone_folder(repo, "orc", tmp_path / "zwt/orc")
    (repo / ".git/info/exclude").write_text(".ccting/\n")

    def make_folder(wo, approve=True):
        tree = tmp_path / "wo/orc" / wo
        ports.history.wuji.request_folder(repo, "orc", f"rwt-{wo}", tree, ("docs",))
        path = f"docs/{wo}"
        (tree / path).write_text(f"work for {wo}\n")
        ports.history.wuji.save(tree, (path,), f"work for {wo}")
        commit = git(tree, "rev-parse", "HEAD")
        team.save_wo({"wo": wo, "zone": "orc", "workspace": f"rwt-{wo}",
                      "bookmark": "zone/orc", "tree": str(tree), "paths": ["docs"],
                      "base": base, "zone_boundary": base})
        if approve:
            approvals = team.dir / "approvals"
            approvals.mkdir(parents=True, exist_ok=True)
            (approvals / f"{commit}.json").write_text(json.dumps({
                "zone": f"docs:{wo}", "commit_id": commit, "how": "docs-seat",
                "approved": "2026-12-25T00:00:00Z", "previous": None,
            }))
        return SimpleNamespace(wo=wo, tree=tree, commit=commit)

    return SimpleNamespace(ports=ports, team=team, git=git, repo=repo, remote=remote,
                           base=base, make_folder=make_folder)


def _index(folder, content):
    index = folder / ".ccting/ccting.db"
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(content)
    return index


def _exit(ports, team):
    try:
        return cmd_docs_close(ports, team, SimpleNamespace())
    except SystemExit as exc:
        return exc.code


@pytest.mark.parametrize("case", [
    "job-closed", "follow-closed", "unpublished", "no-approval", "dirty",
    "read-back-failed", "no-ccting-uninit", "parent-index-kept",
    "sibling-index-kept", "active-holder", "read-back-plain",
    "read-back-credentials-emit", "read-back-credentials-fault",
    "kept-credentials-emit", "kept-credentials-fault", "accept-positions-closed",
    "withdrawn-removed", "two-withdrawals", "approval-then-withdrawal", "withdrawal-then-approval",
])
def test_cmd_docs_close(docs_close_case, capsys, monkeypatch, case):
    c = docs_close_case
    wo = "docs-follow-abcd" if case == "follow-closed" else "docs-orc-job-7"
    folder = c.make_folder(wo, approve=case not in ("no-approval", "withdrawn-removed", "two-withdrawals"))
    unmoved = ("unpublished", "withdrawn-removed", "two-withdrawals", "approval-then-withdrawal")
    if case not in unmoved:
        c.git(c.repo, "push", "backup", f"{folder.commit}:refs/heads/develop-1.x")
    read_back = c.base if case in unmoved else folder.commit
    if case == "approval-then-withdrawal":
        approval = c.team.dir / "approvals" / f"{folder.commit}.json"
        record = json.loads(approval.read_text())
        record.update(approved="2026-12-24T00:00:00Z", published=True)
        approval.write_text(json.dumps(record))
    if case in ("withdrawn-removed", "two-withdrawals", "approval-then-withdrawal", "withdrawal-then-approval"):
        change_id = "b-newer" if case == "two-withdrawals" else "withdrawn-docs-change"
        entries = [(change_id, "2026-12-24T00:00:00Z" if case == "withdrawal-then-approval"
                    else "2026-12-25T00:00:00Z")]
        if case == "two-withdrawals":
            entries.insert(0, ("a-older", "2026-12-24T00:00:00Z"))
        withdrawn = c.team.dir / "withdrawn"
        withdrawn.mkdir(parents=True, exist_ok=True)
        for name, time in entries:
            ref = f"refs/archive/squash/{name}"
            c.git(c.repo, "update-ref", ref, folder.commit)
            (withdrawn / f"{name}.json").write_text(json.dumps({
                "change_id": name, "commit_id": folder.commit, "zone": f"docs:{wo}",
                "reason": "withdrawn", "time": time, "ref": ref, "approved": None,
            }))
    if case == "accept-positions-closed":
        c.git(c.repo, "merge", "--ff-only", folder.commit)
    if case == "dirty":
        unsaved = folder.tree / "docs/unsaved"
        unsaved.write_text("unsaved")
    if case == "read-back-failed":
        c.remote.rename(c.remote.with_name("away.git"))
    if case.startswith("read-back-credentials") or case == "read-back-plain":
        remote = "https://user:token@host/x"
        if case != "read-back-plain":
            c.team.m["heads_remote"] = remote

        def fail_read_back(*args, **kwargs):
            message = "fatal: refused" if case == "read-back-plain" else f"fatal: unable to access {remote}"
            raise GitError("git failed", stderr=message.encode())

        monkeypatch.setattr(c.ports.git_history, "remote_refs", fail_read_back)
    if case.startswith("kept-credentials"):
        def fail_remove(*args, **kwargs):
            raise OSError("cannot remove from https://user:token@host/x")

        monkeypatch.setattr(docs_close, "request_worktree", fail_remove)
    if case in ("no-ccting-uninit", "active-holder"):
        own_index = _index(folder.tree, "own index")
    if case == "no-ccting-uninit":
        ting_log = c.repo.parent / "ting.log"
        ting_log.write_text("")
        listing = json.dumps({"projects": [{"root": str(folder.tree)}]})
        for tool in ("ccting", "tingclean"):
            executable = c.repo.parent / tool
            executable.write_text(
                f"#!/bin/sh\nprintf '%s\\n' \"{tool} $*\" >> '{ting_log}'\n"
                f"if [ \"$*\" = \"project list --json\" ]; then printf '%s\\n' '{listing}'; fi\n")
            executable.chmod(0o755)
        monkeypatch.setenv("PATH", f"{c.repo.parent}{os.pathsep}{os.environ['PATH']}")
        monkeypatch.setattr(c.ports, "find_tool", lambda name: (str(c.repo.parent / name), [])
                            if name in ("ccting", "tingclean") else (None, []))
    if case == "parent-index-kept":
        parent_index = _index(folder.tree.parent, "parent index")
        root_index = _index(c.repo, "root index")
    if case == "sibling-index-kept":
        sibling = c.make_folder("docs-follow-sibling", approve=False)
        sibling_index = _index(sibling.tree, "sibling index")
    fault_log = fault_log_path(c.ports.home)
    prior_faults = fault_log.read_text().splitlines() if fault_log.exists() else []
    holder = subprocess.Popen(["sleep", "60"], cwd=folder.tree) if case == "active-holder" else None
    capsys.readouterr()
    try:
        if case == "accept-positions-closed":
            ref = "refs/heads/develop-1.x"
            result = accepted_publications(c.ports, c.team, {ref: c.base}, {ref: folder.commit})
        else:
            result = _exit(c.ports, c.team)
    finally:
        if holder is not None:
            holder.kill()
            holder.wait()
    output = capsys.readouterr().out.splitlines()
    live = c.team.wo_file(wo)
    retired = live.with_suffix(".retired.json")
    if case == "accept-positions-closed":
        assert any(row["commit"] == folder.commit for row in published_rows(c.ports, c.team))
    if case in ("withdrawn-removed", "two-withdrawals", "approval-then-withdrawal"):
        assert result is None
        assert not folder.tree.exists() and not live.exists() and retired.exists()
        assert json.loads(retired.read_text())["removed_by"] == "docs-close"
        refs = c.git(c.repo, "for-each-ref", "--format=%(objectname)", "refs/wuji/dropped/").splitlines()
        assert folder.commit in refs
        removed = [line for line in output if line.startswith(f"removed {wo}: ")]
        assert len(removed) == 1 and change_id in removed[0]
        if case == "two-withdrawals":
            assert "a-older" not in removed[0]
        return
    if case == "read-back-plain" or "credentials" in case:
        lines = fault_log.read_text().splitlines()
        assert lines[:len(prior_faults)] == prior_faults
        assert len(lines) == len(prior_faults) + 1
        fault = parse_fault_line(lines[-1])
        assert fault is not None
        if case == "read-back-plain":
            assert result == 7
            assert fault.reason == "docs-close-read-back backup develop-1.x: fatal: refused"
            assert fault.reason in output
        else:
            is_kept = case.startswith("kept-")
            assert result == (6 if is_kept else 7)
            prefix = f"kept {wo}: " if is_kept else "docs-close-read-back "
            if case.endswith("emit"):
                line = next(line for line in output if line.startswith(prefix))
            else:
                line = fault.reason
                assert line.startswith(f"docs-close-kept {wo}: " if is_kept else prefix)
            assert "https://host/x" in line
            assert "user:token" not in line and "token" not in line
            assert all("token" not in line for line in output)
        assert folder.tree.exists() and live.exists() and not retired.exists()
        return
    kept = {"unpublished": "is not on develop-1.x", "no-approval": "no docs approval",
            "dirty": "unsaved changes", "active-holder":
            f"an active holder uses it (pid {holder.pid})" if holder else ""}
    if case in kept or case == "read-back-failed":
        assert result == (7 if case == "read-back-failed" else 6)
        assert folder.tree.exists() and live.exists() and not retired.exists()
        if case in kept:
            assert any(line.startswith(f"kept {wo}: ") and kept[case] in line for line in output)
        if case == "dirty":
            assert unsaved.read_text() == "unsaved"
        if case == "active-holder":
            assert own_index.read_text() == "own index"
        if case == "read-back-failed":
            lines = fault_log.read_text().splitlines()
            assert lines[:len(prior_faults)] == prior_faults
            assert len(lines) == len(prior_faults) + 1
            fault = parse_fault_line(lines[-1])
            assert fault is not None and fault.reason.startswith("docs-close-read-back")
        return
    assert result == (6 if case == "sibling-index-kept" else None)
    assert not folder.tree.exists() and not live.exists() and retired.exists()
    record = json.loads(retired.read_text())
    assert record["removed_by"] == "docs-close"
    assert record["closed"]["approved_commit"] == folder.commit
    assert record["closed"]["branch"] == "develop-1.x"
    assert record["closed"]["read_back"] == read_back
    assert f"closed {wo}: develop-1.x {read_back} holds {folder.commit}" in output
    if case == "no-ccting-uninit":
        assert not own_index.exists()
        assert not [line for line in ting_log.read_text().splitlines()
                    if "uninit" in line or line.startswith("tingclean")]
    if case == "parent-index-kept":
        assert parent_index.read_text() == "parent index"
        assert root_index.read_text() == "root index"
    if case == "sibling-index-kept":
        assert sibling.tree.exists() and sibling_index.read_text() == "sibling index"
        assert c.team.wo_file(sibling.wo).exists()
        assert not c.team.wo_file(sibling.wo).with_suffix(".retired.json").exists()
        assert any(line.startswith(f"kept {sibling.wo}: ") for line in output)
