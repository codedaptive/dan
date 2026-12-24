# codechi:test zit
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.landing.checks.command import tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.model.errors import WujiRefused
from dan.paths.env_prefix import env_prefix
from dan.paths.fault_log import fault_log_path
from dan.program.landing import open_landing


class LandingSavePush:
    def __init__(self, monkeypatch, wuji, remote="backup"):
        self.remote = remote
        self.calls = []
        self.checked = {}
        self.mode = None
        self.unsaved = []
        monkeypatch.setattr(wuji, "save_push", self.save_push, raising=False)

    def save_push(self, folder, paths=(), sentence=None, *, timeout=600) -> dict:
        self.calls.append((folder, paths, sentence, timeout))

        def git(*args):
            return subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, timeout=timeout)

        commit = git("rev-parse", "HEAD").stdout.strip()
        ref = git("symbolic-ref", "HEAD").stdout.strip()
        answer = {"saved": False, "commit": commit, "remote": self.remote, "ref": ref,
                  "remote_commit": None, "unsaved": list(self.unsaved), "kept": True, "reason": ""}

        def refuse(outcome, code, report):
            raise WujiRefused({"ok": False, "verb": "save-push", "outcome": outcome, "exit": code,
                               "lines": [report], **answer, "reason": report})

        if not self.remote or git("config", "--get", f"remote.{self.remote}.url").returncode:
            refuse("no-remote", 2, "checkpoint remote not configured")
        read = git("ls-remote", self.remote, ref)
        if read.returncode:
            refuse("remote-unreachable", 5, read.stderr.strip())
        current = read.stdout.split()[0] if read.stdout.strip() else None
        answer["remote_commit"] = current
        if current and current != self.checked.get(ref) and current != commit:
            refuse("remote-diverged", 3, "remote branch has a foreign commit")
        outcome = "already-pushed" if current == commit else "pushed"
        if outcome == "pushed":
            result = git("push", f"--force-with-lease={ref}:{current or ''}", self.remote, f"HEAD:{ref}")
            if result.returncode:
                refused = "remote rejected" in result.stderr or "hook declined" in result.stderr
                refuse("push-refused" if refused else "push-failed", 3 if refused else 5, result.stderr.strip())
        read = git("ls-remote", self.remote, ref)
        if read.returncode:
            refuse("remote-unreachable", 5, read.stderr.strip())
        answer["remote_commit"] = read.stdout.split()[0] if read.stdout.strip() else None
        if self.mode == "check-mismatch" or answer["remote_commit"] != commit:
            refuse("check-mismatch", 5, "checkpoint read-back does not match")
        self.checked[ref] = commit
        return {"ok": True, "outcome": outcome, **answer}


@pytest.fixture
def checkpoint(tmp_path, monkeypatch):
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
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/base").write_text("base\n")
    git(repo, "add", "app/base")
    git(repo, "commit", "-m", "base")
    origin, backup = tmp_path / "origin.git", tmp_path / "backup.git"
    git(tmp_path, "init", "--bare", origin)
    git(tmp_path, "init", "--bare", backup)
    git(repo, "remote", "add", "origin", "ssh://checkpoints.invalid/origin.git")
    git(repo, "config", f"url.{origin}.insteadOf", "ssh://checkpoints.invalid/origin.git")
    git(repo, "push", "origin", "main")
    git(repo, "remote", "add", "backup", "ssh://checkpoints.invalid/backup.git")
    git(repo, "config", f"url.{backup}.insteadOf", "ssh://checkpoints.invalid/backup.git")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        'heads_remote = "backup"\n[v2]\nsave_push = true\n'
                        '[land]\nenabled = true\nv55 = true\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.home = tmp_path / "home"
    team = ports.team(manifest)
    team.m["land"]["jin"] = 0
    team.m["land"]["check_command"] = ["sh", "-c", "printf '%s' '{\"exit\":0,\"findings\":[]}'"]
    ports.history.wuji.initialize(repo, "main", "integration", team.zones)
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    tree = tmp_path / "wo/app/APP"
    ports.history.wuji.request_folder(repo, "app", "rwt-APP", tree, ("app",))
    (tree / "app/file").write_text("work\n")
    ports.history.wuji.save(tree, ("app/file",), "request work")
    team.save_wo({"wo": "APP", "zone": "app", "workspace": "rwt-APP", "bookmark": "zone/app",
                  "tree": str(tree), "paths": ["app"]})
    standin = LandingSavePush(monkeypatch, ports.history.wuji)
    return SimpleNamespace(ports=ports, team=team, git=git, repo=repo, tree=tree, backup=backup,
                           origin=origin, standin=standin, tmp=tmp_path,
                           ref="refs/heads/req/app/rwt-APP", wo="APP")


def _rows(c):
    path = c.team.dir / "checks/APP.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def _faults(c):
    path = fault_log_path(c.ports.home)
    return [parse_fault_line(line) for line in path.read_text().splitlines()] if path.exists() else []


def _hook(c):
    path = c.backup / "hooks/pre-receive"
    path.write_text("#!/bin/sh\nexit 1\n")
    path.chmod(0o755)
    return path


def _remote(c, remote):
    return c.git(remote, "for-each-ref", "--format=%(objectname)", c.ref)


@pytest.mark.parametrize("case", ["pushed", "already-checked", "push-refused", "check-mismatch",
                                   "remote-unreachable", "dirty", "unswitched", "local-only",
                                   "none", "local-remote"])
def test_tool_check_checkpoint(checkpoint, capsys, case):
    c = checkpoint
    head = c.git(c.tree, "rev-parse", "HEAD")
    if case == "already-checked":
        assert tool_check(c.ports, c.team, c.tree, c.wo, []) == 0
        assert len(c.standin.calls) == 1
    if case == "push-refused":
        hook = _hook(c)
    if case == "check-mismatch":
        c.standin.mode = "check-mismatch"
    if case == "remote-unreachable":
        c.backup.rename(c.tmp / "away.git")
    if case == "dirty":
        (c.tree / "app/dirty").write_text("uncommitted")
    if case == "unswitched":
        c.team.m["v2"].pop("save_push")
    if case == "local-only":
        c.team.m["local_only"] = True
    if case == "none":
        c.team.m["heads_remote"] = "none"
    if case == "local-remote":
        c.git(c.repo, "remote", "set-url", "backup", c.backup)
    before = len(_rows(c))
    result = tool_check(c.ports, c.team, c.tree, c.wo, [])
    output = capsys.readouterr().out
    if case in ("push-refused", "check-mismatch", "remote-unreachable", "dirty"):
        assert result == 7
        assert len(_rows(c)) == before
        assert c.tree.exists() and c.git(c.tree, "rev-parse", "HEAD") == head
        assert "checkpoint" not in c.team.wo(c.wo)
        if case == "dirty":
            assert not c.standin.calls
            assert (c.tree / "app/dirty").exists()
            assert "app/dirty" in output and "ccwuji save" in output
        else:
            assert len(_faults(c)) == 1
            assert _faults(c)[0].reason.startswith("save-push-" + case)
        if case == "push-refused":
            assert "push-refused" in output
            hook.unlink()
            assert tool_check(c.ports, c.team, c.tree, c.wo, []) == 0
            assert _remote(c, c.backup) == head
        return
    assert result == 0
    assert len(_rows(c)) == before + 1
    assert _rows(c)[-1]["tree"] == c.git(c.tree, "rev-parse", "HEAD^{tree}")
    if case in ("pushed", "already-checked"):
        assert len(c.standin.calls) == 1
        assert _remote(c, c.backup) == head
        assert _remote(c, c.origin) == ""
        assert c.team.wo(c.wo)["checkpoint"] == head
    else:
        assert not c.standin.calls
    if case == "local-remote":
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason.startswith("save-push-local-remote")
        assert "backup" in _faults(c)[0].reason


@pytest.mark.parametrize("case", ["pushed", "already-checked", "push-refused"])
def test_join_checkpoint(checkpoint, capsys, case):
    c = checkpoint
    head = c.git(c.tree, "rev-parse", "HEAD")
    zone = c.git(c.repo, "rev-parse", "zone/app")
    if case != "already-checked":
        c.team.m["v2"].pop("save_push")
    assert tool_check(c.ports, c.team, c.tree, c.wo, []) == 0
    c.team.m["v2"]["save_push"] = True
    if case == "already-checked":
        assert len(c.standin.calls) == 1
    if case == "push-refused":
        hook = _hook(c)
        with pytest.raises(SystemExit) as error:
            cmd_join(c.ports, c.team, SimpleNamespace(wo=c.wo))
        assert error.value.code == 7
        assert "joined" not in c.team.wo(c.wo)
        assert c.git(c.repo, "rev-parse", "zone/app") == zone
        assert c.tree.exists()
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason.startswith("save-push-push-refused")
        hook.unlink()
    cmd_join(c.ports, c.team, SimpleNamespace(wo=c.wo))
    assert "joined APP:" in capsys.readouterr().out
    assert _remote(c, c.backup) == head
    assert len(c.standin.calls) == (2 if case == "push-refused" else 1)


@pytest.mark.parametrize("case", ["pushed", "push-refused", "unsaved", "dirty-forced", "contained"])
def test_remove_checkpoint(checkpoint, capsys, case):
    c = checkpoint
    if case == "contained":
        c.ports.history.wuji.request_folder(c.repo, "app", "rwt-EMPTY", c.tmp / "wo/app/EMPTY", ("app",))
        c.tree = c.tmp / "wo/app/EMPTY"
        c.wo = "EMPTY"
        c.team.save_wo({"wo": c.wo, "zone": "app", "workspace": "rwt-EMPTY", "bookmark": "zone/app",
                        "tree": str(c.tree), "paths": ["app"]})
    head = c.git(c.tree, "rev-parse", "HEAD")
    if case == "push-refused":
        _hook(c)
    if case == "unsaved":
        c.standin.unsaved = ["app/x"]
    if case == "dirty-forced":
        (c.tree / "app/dirty").write_text("uncommitted")
    args = SimpleNamespace(wo=c.wo, force=case == "dirty-forced", drop=True, reason="given up")
    if case in ("push-refused", "unsaved", "dirty-forced"):
        with pytest.raises(SystemExit) as error:
            cmd_folder_remove(c.ports, c.team, args)
        assert error.value.code == 7
        assert c.tree.exists() and c.team.wo_file(c.wo).exists()
        assert not c.team.wo_file(c.wo).with_suffix(".retired.json").exists()
        if case == "push-refused":
            assert len(_faults(c)) == 1
            assert _faults(c)[0].reason.startswith("save-push-push-refused")
        if case == "unsaved":
            assert "app/x" in capsys.readouterr().out
        if case == "dirty-forced":
            assert (c.tree / "app/dirty").exists()
            assert "app/dirty" in capsys.readouterr().out
            assert not c.standin.calls
        return
    cmd_folder_remove(c.ports, c.team, args)
    assert not c.tree.exists()
    assert c.team.wo_file(c.wo).with_suffix(".retired.json").exists()
    if case == "pushed":
        assert _remote(c, c.backup) == head
        assert len(c.standin.calls) == 1
    else:
        assert not c.standin.calls


@pytest.mark.parametrize("case,expected", [("backup", "backup"), ("unset", "origin"), ("none", None),
                                         ("local-only", None), ("unswitched", None)])
def test_setup_checkpoint_remote(checkpoint, monkeypatch, case, expected):
    c = checkpoint
    if case == "unset":
        c.team.m.pop("heads_remote")
    if case == "none":
        c.team.m["heads_remote"] = "none"
    if case == "local-only":
        c.team.m["local_only"] = True
    if case == "unswitched":
        c.team.m["v2"].pop("save_push")
    calls = []
    monkeypatch.setattr(c.ports.history, "setup_repo", lambda *args, **kwargs: calls.append(kwargs))
    assert ensure_ccwuji_repo(c.ports, c.team) is True
    assert len(calls) == 1
    assert calls[0].get("checkpoint_remote") == expected
