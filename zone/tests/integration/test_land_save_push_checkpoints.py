# codechi:test zit
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.landing.checks.command import tool_check
from dan.landing.folders.join import cmd_join
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.model.errors import JjError, WujiRefused
from dan.paths.env_prefix import env_prefix
from dan.paths.fault_log import fault_log_path
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow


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
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    ports.home = tmp_path / "home"
    team = ports.team(manifest)
    team.m["land"]["jin"] = 0
    team.m["land"]["check_command"] = ["sh", "-c", "printf '%s' '{\"exit\":0,\"findings\":[]}'"]
    ports.history.wuji.initialize(repo, "main", "integration", team.zones, checkpoint_remote="backup")
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    tree = tmp_path / "wo/app/APP"
    ports.history.wuji.request_folder(repo, "app", "rwt-APP", tree, ("app",))
    (tree / "app/file").write_text("work\n")
    ports.history.wuji.save(tree, ("app/file",), "request work")
    team.save_wo({"wo": "APP", "zone": "app", "workspace": "rwt-APP", "bookmark": "zone/app",
                  "tree": str(tree), "paths": ["app"]})
    received = tmp_path / "received"
    hook = backup / "hooks/post-receive"
    hook.write_text(f"#!/bin/sh\nwhile read old new ref; do echo \"$ref $new\" >> {shlex.quote(str(received))}; done\n")
    hook.chmod(0o755)
    return SimpleNamespace(ports=ports, team=team, git=git, repo=repo, tree=tree, backup=backup,
                           origin=origin, received=received, tmp=tmp_path,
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


def _received(c):
    return c.received.read_text().splitlines() if c.received.exists() else []


def _switch_off(c, case):
    if case == "unswitched":
        c.team.m["v2"].pop("save_push")
    elif case == "none":
        c.team.m["heads_remote"] = "none"
    elif case == "local-only":
        c.team.m["local_only"] = True
    elif case in ("missing-remote", "dot-remote", "path-remote"):
        c.team.m["heads_remote"] = {"missing-remote": "ghost", "dot-remote": ".",
                                    "path-remote": str(c.backup)}[case]


@pytest.mark.parametrize("case", ["pushed", "already-checked", "push-refused", "remote-unreachable",
                                  "remote-diverged", "dirty", "unswitched", "none", "local-only", "local-remote",
                                  "missing-remote", "dot-remote", "path-remote", "file-url-remote"])
def test_tool_check_checkpoint(checkpoint, capsys, monkeypatch, case):
    c = checkpoint
    head = c.git(c.tree, "rev-parse", "HEAD")
    _switch_off(c, case)
    calls = []
    if case in ("missing-remote", "dot-remote", "path-remote"):
        monkeypatch.setattr(c.ports.history.wuji, "save_push", lambda *args, **kwargs: calls.append((args, kwargs)) or {})
    if case == "already-checked":
        assert tool_check(c.ports, c.team, c.tree, c.wo, []) == 0
        assert _received(c) == [f"{c.ref} {head}"]
    if case == "push-refused":
        hook = _hook(c)
    if case == "remote-unreachable":
        c.backup.rename(c.tmp / "away.git")
    if case == "remote-diverged":
        c.git(c.repo, "commit", "--allow-empty", "-m", "foreign")
        foreign = c.git(c.repo, "rev-parse", "HEAD")
        c.git(c.backup, "fetch", c.repo, f"main:{c.ref}")
    if case == "dirty":
        (c.tree / "app/dirty").write_text("uncommitted")
    if case == "local-remote":
        c.git(c.repo, "remote", "set-url", "backup", c.backup)
    if case == "file-url-remote":
        c.git(c.repo, "remote", "set-url", "backup", f"file://{c.backup}")
    before = len(_rows(c))
    result = tool_check(c.ports, c.team, c.tree, c.wo, [])
    output = capsys.readouterr().out
    if case in ("push-refused", "remote-unreachable", "remote-diverged", "dirty"):
        assert result == 7
        assert len(_rows(c)) == before
        assert c.tree.exists() and c.git(c.tree, "rev-parse", "HEAD") == head
        assert "checkpoint" not in c.team.wo(c.wo)
        assert _received(c) == []
        if case == "dirty":
            assert "app/dirty" in output and "ccwuji save" in output
            return
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason.startswith("save-push-" + case)
        if case == "push-refused":
            hook.unlink()
        elif case == "remote-unreachable":
            (c.tmp / "away.git").rename(c.backup)
        else:
            assert _remote(c, c.backup) == foreign
            c.git(c.backup, "update-ref", "-d", c.ref)
        assert tool_check(c.ports, c.team, c.tree, c.wo, []) == 0
        assert _remote(c, c.backup) == head
        assert _received(c) == [f"{c.ref} {head}"]
        assert len(_rows(c)) == before + 1
        return
    if case in ("missing-remote", "dot-remote", "path-remote"):
        assert calls == []
        assert "checkpoint" not in c.team.wo(c.wo)
        assert len(_faults(c)) == 1
        reason = _faults(c)[0].reason
        if case == "path-remote":
            assert json.dumps(str(c.backup)) == f'"{c.backup}"'
            assert reason == f"save-push-local-remote {c.backup}: {c.backup}"[:254]
        else:
            assert reason == {"missing-remote": "save-push-missing-remote ghost: no such remote",
                              "dot-remote": "save-push-local-remote .: ."}[case]
    assert result == 0
    assert len(_rows(c)) == before + 1
    assert _rows(c)[-1]["tree"] == c.git(c.tree, "rev-parse", "HEAD^{tree}")
    if case in ("pushed", "already-checked"):
        assert _received(c) == [f"{c.ref} {head}"]
        assert _remote(c, c.backup) == head
        assert _remote(c, c.origin) == ""
        assert c.team.wo(c.wo)["checkpoint"] == head
    else:
        assert _received(c) == []
    if case == "local-remote":
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason.startswith("save-push-local-remote")
        assert "backup" in _faults(c)[0].reason
        assert str(c.backup) in _faults(c)[0].reason
    if case == "file-url-remote":
        assert "checkpoint" not in c.team.wo(c.wo)
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason == f"save-push-local-remote backup: file://{c.backup}"


@pytest.mark.parametrize("case", ["refused-lines", "unreachable-lines", "error-text", "local-remote-fault", "join-refused"])
def test_save_push_credentials(checkpoint, capsys, monkeypatch, case):
    c = checkpoint
    remote = "file://user:token@host/x" if case == "local-remote-fault" else "https://user:token@host/x"
    c.team.m["heads_remote"] = remote
    calls = []
    if case != "local-remote-fault":
        c.git(c.repo, "config", f"url.{c.backup}.insteadOf", remote)

        def fail(*args, **kwargs):
            calls.append((args, kwargs))
            if case == "error-text":
                raise JjError(f"ccwuji save-push: could not reach {remote}")
            outcome = "remote-unreachable" if case == "unreachable-lines" else "push-refused"
            raise WujiRefused({"ok": False, "outcome": outcome,
                               "lines": [f"fatal: unable to access '{remote}/': refused"]}, verb="save-push")

        monkeypatch.setattr(c.ports.history.wuji, "save_push", fail)
    if case == "join-refused":
        with pytest.raises(SystemExit) as error:
            cmd_join(c.ports, c.team, SimpleNamespace(wo=c.wo))
        result = error.value.code
    else:
        result = tool_check(c.ports, c.team, c.tree, c.wo, [])
    output = capsys.readouterr().out.splitlines()
    assert c.team.m["heads_remote"] == remote
    assert len(_faults(c)) == 1
    reason = _faults(c)[0].reason
    if case == "local-remote-fault":
        assert result == 0
        assert reason == "save-push-local-remote file://host/x: file://host/x"
    else:
        outcome = {"error-text": "push-failed", "unreachable-lines": "remote-unreachable"}.get(case, "push-refused")
        label = "join" if case == "join-refused" else "tool-check"
        assert result == 7 and calls == [((c.tree,), {})]
        assert reason.startswith(f"save-push-{outcome}")
        assert f"{label} APP: not pushed: ccwuji save-push {outcome}" in output
        assert any("https://host/x" in line for line in output)
    for text in [*output, *[fault.reason for fault in _faults(c)], *fault_log_path(c.ports.home).read_text().splitlines()]:
        assert "token" not in text and "user:" not in text


@pytest.mark.parametrize("case", ["pushed", "already-checked", "push-refused", "unswitched", "none", "local-only"])
def test_join_checkpoint(checkpoint, capsys, case):
    c = checkpoint
    head = c.git(c.tree, "rev-parse", "HEAD")
    zone = c.git(c.repo, "rev-parse", "zone/app")
    if case != "already-checked":
        c.team.m["v2"].pop("save_push")
    assert tool_check(c.ports, c.team, c.tree, c.wo, []) == 0
    c.team.m["v2"]["save_push"] = True
    _switch_off(c, case)
    if case == "already-checked":
        assert _received(c) == [f"{c.ref} {head}"]
    if case == "push-refused":
        hook = _hook(c)
        with pytest.raises(SystemExit) as error:
            cmd_join(c.ports, c.team, SimpleNamespace(wo=c.wo))
        assert error.value.code == 7
        assert "joined" not in c.team.wo(c.wo)
        assert c.git(c.repo, "rev-parse", "zone/app") == zone
        assert c.tree.exists()
        assert _received(c) == []
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason.startswith("save-push-push-refused")
        hook.unlink()
    cmd_join(c.ports, c.team, SimpleNamespace(wo=c.wo))
    assert "joined APP:" in capsys.readouterr().out
    assert c.tree.exists()
    if case in ("pushed", "already-checked", "push-refused"):
        assert _remote(c, c.backup) == head
        assert _received(c) == [f"{c.ref} {head}"]
    else:
        assert _received(c) == []


@pytest.mark.parametrize("case", ["pushed", "already-checked", "push-refused", "unsaved", "dirty-forced", "contained",
                                  "unswitched", "none", "local-only"])
def test_remove_checkpoint(checkpoint, capsys, case):
    c = checkpoint
    if case == "contained":
        c.ports.history.wuji.request_folder(c.repo, "app", "rwt-EMPTY", c.tmp / "wo/app/EMPTY", ("app",))
        c.tree = c.tmp / "wo/app/EMPTY"
        c.wo = "EMPTY"
        c.team.save_wo({"wo": c.wo, "zone": "app", "workspace": "rwt-EMPTY", "bookmark": "zone/app",
                        "tree": str(c.tree), "paths": ["app"]})
    head = c.git(c.tree, "rev-parse", "HEAD")
    _switch_off(c, case)
    if case == "already-checked":
        assert tool_check(c.ports, c.team, c.tree, c.wo, []) == 0
        assert _received(c) == [f"{c.ref} {head}"]
    if case == "push-refused":
        hook = _hook(c)
    if case == "dirty-forced":
        (c.tree / "app/dirty").write_text("uncommitted")
    if case == "unsaved":
        (c.tree / ".lead-keep").write_text("uncommitted")
    args = SimpleNamespace(wo=c.wo, force=case == "dirty-forced", drop=True, reason="given up")
    if case in ("push-refused", "unsaved", "dirty-forced"):
        with pytest.raises(SystemExit) as error:
            cmd_folder_remove(c.ports, c.team, args)
        assert error.value.code == 7
        assert c.tree.exists() and c.team.wo_file(c.wo).exists()
        assert not c.team.wo_file(c.wo).with_suffix(".retired.json").exists()
        if case == "unsaved":
            assert ".lead-keep" in capsys.readouterr().out
            assert _received(c) == [f"{c.ref} {head}"]
            assert _remote(c, c.backup) == head
            return
        assert _received(c) == []
        if case == "dirty-forced":
            assert "app/dirty" in capsys.readouterr().out
            return
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason.startswith("save-push-push-refused")
        hook.unlink()
    cmd_folder_remove(c.ports, c.team, args)
    assert not c.tree.exists()
    assert c.team.wo_file(c.wo).with_suffix(".retired.json").exists()
    if case in ("pushed", "already-checked", "push-refused"):
        assert _remote(c, c.backup) == head
        assert _received(c) == [f"{c.ref} {head}"]
    else:
        assert _received(c) == []


@pytest.mark.parametrize("case,expected", [("backup", "backup"), ("unset", "origin"), ("none", None),
                                         ("local-only", None), ("unswitched", None),
                                         ("missing-remote", None), ("dot-remote", None)])
def test_setup_checkpoint_remote(checkpoint, monkeypatch, case, expected):
    c = checkpoint
    if case in ("missing-remote", "dot-remote"):
        _switch_off(c, case)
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
    if case == "missing-remote":
        assert len(_faults(c)) == 1
        assert _faults(c)[0].reason == "save-push-missing-remote ghost: no such remote"
