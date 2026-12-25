# codechi:test zit
"""Restart selection and recovery of the validation clone and live checkout."""
import json
import os
import plistlib
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.runners.jobs import service_jobs, service_plist
from dan.landing.validation import bisect, check, checkout, disk, install, restarts, runner, services
from dan.program.landing import open_landing
from dan.testing.validation import validation_inputs
from dan.testing.landing_folders import memory


@pytest.fixture
def team():
    return SimpleNamespace(m={}, dir=Path("/checkout"), repo=Path("/checkout"), manifest=Path("/teams/demo.toml"),
                           notify=Mock(), c=lambda key, default: default)


def test_three_runner_jobs_use_checkout_and_home(team):
    ports = memory()
    jobs = service_jobs(ports, team)
    assert [job[1] for job in jobs] == ["queue-run", "recheck-run", "validate-run"]
    for (label, command, path, log), role in zip(jobs, ["land", "recheck", "validate"], strict=True):
        assert label == f"com.codeteam.codeteam-{role}.demo"
        assert path == ports.files.home / "Library/LaunchAgents" / f"{label}.plist"
        assert log == team.dir / f"{command}.log"
        plist = plistlib.loads(service_plist(ports, team, label, command, log).encode())
        assert plist["KeepAlive"] and plist["RunAtLoad"] and plist["ProcessType"] == "Interactive"
        assert plist["ProgramArguments"] == [ports.python, "/repo/bin/codeteam-land", str(team.manifest), command]
        assert plist["EnvironmentVariables"]["PATH"] == (
            "/repo/bin:/repo/v2/bin:/home/user/.cargo/bin:/opt/homebrew/bin:/home/user/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        )


@pytest.mark.parametrize("local,present", [(False, False), (False, True), (True, True)])
def test_only_own_program_refreshes_lanes_and_build_queue(team, local, present, monkeypatch):
    ports = validation_inputs(buildq_dir=Mock(return_value=Path("/queue")), program_modules=Mock(return_value=set()))
    if not local:
        team.repo = Path("/fork")
    if present:
        ports.files.ensure_folder(team.repo / "bin")
        ports.files.write_text(team.repo / "bin/codeteam-land", "")
    monkeypatch.setattr(checkout, "out", Mock(return_value="lib/dan/buildq/runner.py"))
    effects = {}
    for name in ("refresh_team_lanes", "request_runner_restarts", "restart_repo_loops", "request_buildq_restart"):
        effects[name] = Mock()
        monkeypatch.setattr(checkout, name, effects[name])
    checkout.after_promote(ports, team, "old", "tip")
    assert effects["refresh_team_lanes"].called == local
    if local:
        effects["request_buildq_restart"].assert_called_once_with(
            ports, Path("/queue"), "tip", ["lib/dan/buildq/runner.py"])
    else:
        effects["request_buildq_restart"].assert_not_called()
    assert effects["request_runner_restarts"].called == present
    assert effects["restart_repo_loops"].called == present


def test_restarts_follow_program_and_manifest_changes(team, monkeypatch):
    ports = validation_inputs(program_modules=Mock(return_value=set()))
    for name in ("bin/codeteam-land", "v2/bin/codeteam2"):
        path = team.repo / name
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, "")
    changed = Mock(return_value=["teams/demo.toml", "teams/a/other.toml", "docs/a"])
    monkeypatch.setattr(checkout, "changed_since", changed)
    assert checkout._owed_restarts(ports, team, "old", "tip") == (False, None, {team.repo / "teams/demo.toml"})
    changed.return_value = ["bin/buildq/job.py", "bin/buildq2/job.py", "bin/buildq/main.py"]
    assert checkout._owed_restarts(ports, team, "old", "tip") == (False, ["bin/buildq/job.py", "bin/buildq/main.py"], set())
    package = ["lib/dan/buildq/runner/main.py", "lib/dan/buildq/queue.py"]
    changed.return_value = [package[0], "lib/dan/buildq/CONDITIONS.md", package[1]]
    assert checkout._owed_restarts(ports, team, "old", "tip")[1] == package
    changed.side_effect = OSError("unknown diff")
    assert checkout._owed_restarts(ports, team, "old", "tip") == (True, [], None)
    assert checkout._owed_restarts(ports, team, None, "tip") == (True, [], None)


def test_own_checkout_resolves_symlinks(team):
    ports = validation_inputs()
    team.repo = ports.home / "link"
    ports.files.symlink(team.repo, str(ports.root))
    assert restarts.own_checkout(ports, team)
    team.repo = ports.home
    assert not restarts.own_checkout(ports, team)


def test_failed_checkout_restores_index_and_kept_content(team, monkeypatch):
    ports = validation_inputs()
    path = team.repo / "asset"
    ports.files.write(path, b"original")
    git = Mock(side_effect=[SimpleNamespace(returncode=1, stderr="checkout failed"),
                            SimpleNamespace(returncode=1, stderr="restore failed")])
    monkeypatch.setattr(checkout, "git", git)
    message = checkout._move_live_checkout_error(ports, team, "main", {path: "pointer"})
    assert "checkout failed" in message and "restore failed" in message
    assert git.call_args.args[2:] == ("read-tree", "-q", "--reset", "-u", "HEAD")
    assert ports.files.read_bytes(path) == b"original"


@pytest.mark.parametrize("refused", [False, True], ids=["missing", "refused"])
def test_missing_manifest_does_not_prevent_other_restart_requests(team, refused):
    if refused:
        from dan.landing.shared.v54_refused import V54Refused

        error = V54Refused("v5.4 landing no longer exists; remove v55 = false")
    else:
        error = OSError("gone")
    jobs = [(Path("/gone"), "recheck-run"), (team.manifest, "queue-run"), (Path("/other"), "validate-run")]
    ports = validation_inputs(runner_jobs=Mock(return_value=jobs), team=Mock(side_effect=[error, team]))
    if refused:
        ports.diagnostic = Mock()
    try:
        services.request_runner_restarts(ports, team, "tip", {team.manifest, Path("/gone")})
    except SystemExit as exc:
        pytest.fail(f"refused sibling stopped restarts: {exc.code}")
    if not refused:
        assert "gone" in team.notify.call_args.args[-1]
    else:
        team.notify.assert_not_called()
        ports.diagnostic.assert_called_once_with(
            "/gone not restarted at tip: v5.4 landing no longer exists; remove v55 = false")
    assert ports.team.call_count == 2
    assert json.loads(ports.files.read_text(team.dir / "restart/queue-run.json"))["tip"] == "tip"
    assert not ports.files.exists(team.dir / "restart/validate-run.json")


def test_restart_repo_loops_skips_refused_manifest(team):
    from dan.landing.shared.v54_refused import V54Refused
    from dan.landing.validation.loops import restart_repo_loops
    from dan.model.process import Result

    ports = validation_inputs()
    ports.diagnostic = Mock()
    refused = Path("/teams/bad.toml")
    manifests = [Path("/teams/aaa.toml"), refused, team.manifest]
    targets = {manifest: SimpleNamespace(manifest=manifest, root=Path("/team-root"), m={"worktree_root": "/team-root"},
                                         notify=Mock(), c=lambda key, default: default)
               for manifest in (manifests[0], manifests[2])}

    def load(manifest, create=False):
        if manifest == refused:
            raise V54Refused("v5.4 landing no longer exists; remove v55 = false")
        return targets[manifest]

    ports.team = Mock(side_effect=load)
    ports.proc.programs["loop"] = lambda invocation: (60, Result(0))
    pids = [ports.proc.spawn_detached(["loop"]) for _ in manifests]
    program = ports.root / "v2/bin/codeteam2"
    listing = "".join(f"{pid} python3 {program} run {manifest}\n" for pid, manifest in zip(pids, manifests, strict=True))
    ports.proc.programs["ps"] = lambda invocation: (0, Result(0, listing.encode()))
    ensure = Mock(return_value=(0, Result(0)))
    ports.proc.programs[str(program)] = ensure

    restart_repo_loops(ports, team, "0123456789abcdef")

    assert [call.args[0].argv for call in ensure.call_args_list] == [
        (str(program), "ensure-loop", str(manifests[0])),
        (str(program), "ensure-loop", str(manifests[2])),
    ]
    assert not ports.proc.pid_alive(pids[0])
    assert ports.proc.pid_alive(pids[1])
    assert not ports.proc.pid_alive(pids[2])
    team.notify.assert_not_called()
    ports.diagnostic.assert_called_once_with(
        "/teams/bad.toml not restarted at 0123456789: v5.4 landing no longer exists; remove v55 = false")


@pytest.mark.parametrize("fault", [False, True])
def test_lane_refresh_reports_each_failure(team, fault):
    refresh = Mock(return_value=["one", "two"])
    if fault:
        refresh.side_effect = ValueError("unreadable")
    ports = validation_inputs(refresh_lanes=refresh)
    services.refresh_team_lanes(ports, team, ["teams/demo.toml"], "tip")
    notes = [call.args[-1] for call in team.notify.call_args_list]
    if fault:
        assert len(notes) == 1 and "unreadable" in notes[0]
    else:
        assert notes == ["one", "two"]


@pytest.mark.parametrize("free,clean,after", [(None, False, None), (60, False, None), (59, True, 65), (1, True, None)])
def test_disk_floor_preserves_keep_list(team, monkeypatch, free, clean, after):
    ports = validation_inputs()
    monkeypatch.setattr(disk, "tier_host", Mock(return_value=None))
    monkeypatch.setattr(disk, "remote_free_gib", Mock(side_effect=[free, after]))
    ssh = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(disk, "ssh", ssh)
    data = disk.disk_check(ports, team, {"path": "/clone", "keep": ["/weights/", "a b"]})
    assert ssh.called == clean
    if clean:
        command = ssh.call_args.args[2]
        assert all(word in command for word in ("-X", "!/.codegraph", "!/weights", "!/a b"))
        assert data["cleaned"] and data.get("free_after_gib") == after
    assert ("error" in data) == (free is None or (clean and after is None))


def test_shell_tier_skips_disk_probe(team, monkeypatch):
    monkeypatch.setattr(disk, "tier_host", Mock(return_value="wsl"))
    assert "skipped" in disk.disk_check(validation_inputs(), team, {})


def assert_held(ports, team):
    assert ports.files.lock(team.dir / "validate.lock", timeout=0) is None


@pytest.mark.parametrize("command", ["install", "run"])
def test_clone_lock_covers_work_and_releases_on_error(team, command, monkeypatch):
    ports = validation_inputs(line_buffered_stdout=Mock())

    def fail(*args):
        assert_held(ports, team)
        raise ValueError("interrupted")

    if command == "install":
        monkeypatch.setattr(install, "alpha_cfg", Mock(return_value={"host": "remote"}))
        monkeypatch.setattr(install, "install_land_check", fail)
        job = install.cmd_alpha_install
    else:
        monkeypatch.setattr(runner, "drive_buildq_restart", Mock())
        monkeypatch.setattr(runner, "runner_restart", Mock(return_value=False))
        monkeypatch.setattr(runner, "due_validation", Mock(return_value=({}, "tip")))
        monkeypatch.setattr(runner, "run_validation_tick", fail)
        job = runner.cmd_validate_run
    with pytest.raises(ValueError, match="interrupted"):
        job(ports, team, SimpleNamespace(once=True))
    token = ports.files.lock(team.dir / "validate.lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


def test_bisect_confirms_without_recording_validation(team, monkeypatch, capsys):
    ports = validation_inputs()
    monkeypatch.setattr(bisect, "alpha_cfg", Mock(return_value={"local": True}))
    monkeypatch.setattr(bisect, "landings", Mock(return_value=[("good", "a", "A"), ("bad", "b", "B")]))
    monkeypatch.setattr(bisect, "validation_rows", Mock(return_value=[]))
    monkeypatch.setattr(bisect, "bisect_landing", Mock(return_value=1))
    monkeypatch.setattr(bisect, "out", Mock(return_value="code.py"))
    probes = []

    def check(p, t, tier, commit, group):
        assert_held(p, t)
        probes.append(commit)
        return {"result": "pass" if commit == "good" else "fail"}

    monkeypatch.setattr(bisect, "check_at", check)
    bisect.cmd_alpha_bisect(ports, team, SimpleNamespace(hash="bad"))
    assert probes == ["bad", "good"] and team.notify.call_count == 2
    assert "culprit: b at bad (zone B)" in capsys.readouterr().out
    assert not list(ports.files.glob(team.dir, "*.jsonl"))


def test_drop_stale_tracking_refs_without_dereferencing_head(team, monkeypatch):
    from dan.landing.validation import check
    from dan.model.process import Result

    ports = validation_inputs(env={}, land_tool_env="CODETEAM_LAND_TOOL")
    refs = "delete refs/remotes/origin/HEAD\ndelete refs/remotes/origin/old\n"
    git = Mock(return_value=SimpleNamespace(stdout=refs))
    monkeypatch.setattr(check, "git", git)
    update = Mock(return_value=(0, Result(0)))
    ports.proc.programs["git"] = update
    check._drop_origin_refs(ports, "/clone")
    git.assert_called_once_with(ports, "/clone", "for-each-ref", "--format=delete %(refname)", "refs/remotes/origin/", check=False)
    invocation = update.call_args.args[0]
    assert list(invocation.argv) == ["git", "-C", "/clone", "update-ref", "--no-deref", "--stdin"]
    assert invocation.stdin == refs.encode()


@pytest.mark.parametrize("case,deny", [("detached", None), ("checkout-failed", None),
                                       ("checkout-failed", "ignore"), ("checkout-failed", "updateInstead")])
def test_check_at_updates_clone_base_ref_after_run(tmp_path, monkeypatch, case, deny):
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", "CCDAN_")):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()
    clone = tmp_path / "clone"

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "commit", "--allow-empty", "-m", "first")
    first = git(repo, "rev-parse", "main")
    git(tmp_path, "clone", "-q", "--shared", "--no-checkout", str(repo), str(clone))
    if deny:
        git(clone, "config", "receive.denyCurrentBranch", deny)
    git(repo, "commit", "--allow-empty", "-m", "second")
    tip = git(repo, "rev-parse", "main")
    ports = open_landing(repo)
    team = SimpleNamespace(m={"base": "main"}, repo=repo)
    tier = {"local": True, "host": "local", "path": str(clone), "suite": "tests"}

    def run_check(ports, team, tier, h, group, *, suite=None, log=None):
        if case == "detached":
            git(clone, "checkout", "-q", "-f", "--detach", h)
            return {"hash": h, "result": "pass"}
        return {"hash": h, "result": "error", "detail": "checkout failed"}

    monkeypatch.setattr(check, "ensure_land_check", lambda *args: None)
    monkeypatch.setattr(check, "run_land_check", run_check)
    check.check_at(ports, team, tier, first, "validation")
    assert git(clone, "rev-parse", "refs/heads/main") == (tip if case == "detached" else first)


@pytest.mark.parametrize("request_hash", [None, "saved", "other"])
def test_pending_promotion_refuses_a_different_hash(team, monkeypatch, request_hash, capsys):
    from dan.landing.validation import promotion

    team.v55 = False
    ports = validation_inputs(commit_of=lambda repo, h: h)
    path = team.dir / "promote.json"
    old = json.dumps(dict(C="saved", old_integration="old"))
    ports.files.write_text(path, old)
    finish = Mock(return_value="saved")
    monkeypatch.setattr(promotion, "stage7", finish)
    args = SimpleNamespace(hash=request_hash)
    if request_hash == "other":
        with pytest.raises(SystemExit) as exc:
            promotion.cmd_promote(ports, team, args)
        assert exc.value.code == 5
        message = capsys.readouterr().err
        assert all(word in message for word in (str(path), "saved", "other", "old"))
        assert ports.files.read_text(path) == old
        finish.assert_not_called()
    else:
        assert promotion.cmd_promote(ports, team, args) == "saved"
        finish.assert_called_once_with(ports, team, "saved")


@pytest.mark.parametrize("repo,expected", [("/fork", {"mortar"}), ("/production", {"main", "fork"})])
def test_restarts_follow_executable_even_for_external_manifests(team, repo, expected):
    team.repo = Path(repo)
    programs = {"main": "/production", "fork": "/production", "mortar": "/fork"}
    commands = ("queue-run", "recheck-run", "validate-run")

    def jobs(root, agents):
        assert root == team.repo
        return [(Path("/teams") / f"{name}.toml", command)
                for name, program in programs.items() if root == Path(program) for command in commands]

    def target(path, create):
        assert not create
        return SimpleNamespace(m={}, dir=Path("/land") / path.stem)

    ports = validation_inputs(runner_jobs=jobs, team=target)
    services.request_runner_restarts(ports, team, "tip")
    for name in programs:
        paths = ports.files.glob(Path("/land") / name / "restart", "*.json")
        assert {path.stem for path in paths} == (set(commands) if name in expected else set())


@pytest.mark.parametrize("state", ["smudged", "pointer", "wrong-digest", "other-pointer", "staged", "new-base"])
def test_only_unchanged_lfs_files_can_move_with_checkout(team, monkeypatch, state):
    import hashlib

    ports = validation_inputs()
    content = b"x" * (256 * 1024 + 1)
    pointer = f"version https://git-lfs.github.com/spec/v1\noid sha256:{hashlib.sha256(content).hexdigest()}\nsize {len(content)}\n"
    path = "app/file.bin"
    ports.files.ensure_folder(team.repo / "app")
    data = {"pointer": pointer.encode(), "other-pointer": pointer.replace("sha256:", "sha255:").encode(),
            "wrong-digest": b"z" * len(content)}.get(state, content)
    ports.files.write(team.repo / path, data)
    results = [f"{path}\0filter\0lfs\0", "blob", "new" if state == "new-base" else "blob", pointer]
    git = Mock(side_effect=[SimpleNamespace(stdout=value) for value in results])
    monkeypatch.setattr(checkout, "git", git)
    line = ("M  " if state == "staged" else " M ") + path
    expected = pointer if state in ("smudged", "pointer") else None
    assert checkout.lfs_pointer_kept(ports, team.repo, "main", line) == expected
    assert ports.files.read_bytes(team.repo / path) == data


@pytest.mark.parametrize("old,dirty", [(None, ""), ("old", " M app/asset.bin"), ("old", " M app/x\n?? new-file")])
def test_move_precedes_restart_and_dirty_checkout_stays_put(team, monkeypatch, old, dirty):
    ports = validation_inputs(buildq_dir=lambda: team.dir / "buildq")
    team.m = {}
    events = Mock()
    events.move.return_value = ""
    monkeypatch.setattr(checkout, "uncommitted", Mock(return_value=dirty))
    monkeypatch.setattr(checkout, "lfs_pointer_kept", lambda p, r, b, s: "pointer" if s.endswith(".bin") else None)
    monkeypatch.setattr(checkout, "_owed_restarts", Mock(return_value=(True, ["queue.py"], None)))
    monkeypatch.setattr(checkout, "_move_live_checkout_error", events.move)
    monkeypatch.setattr(checkout, "restart_repo_loops", events.loops)
    monkeypatch.setattr(checkout, "request_runner_restarts", events.runners)
    monkeypatch.setattr(checkout, "request_buildq_restart", events.buildq)
    checkout.move_live_checkout(ports, team, old, "published")
    if "new-file" in dirty:
        assert not events.mock_calls
        [notice] = team.notify.call_args_list
        assert notice.args[:2] == ("orc", "NOTE")
        assert all(name in notice.args[2] for name in ("app/x", "new-file", "checkout --detach main"))
    else:
        assert [c[0] for c in events.mock_calls] == ["move", "loops", "runners", "buildq"]
        assert events.move.call_args.args[3] == ({team.repo / "app/asset.bin": "pointer"} if dirty else {})
        events.buildq.assert_called_once_with(ports, team.dir / "buildq", "published", ["queue.py"])
        team.notify.assert_not_called()


def test_clean_product_checkout_detaches_at_base(team, monkeypatch):
    ports = validation_inputs()
    git = Mock(return_value=SimpleNamespace(returncode=0))
    monkeypatch.setattr(checkout, "git", git)
    assert checkout._move_live_checkout_error(ports, team, "main", {}) == ""
    git.assert_called_once_with(ports, team.repo, "checkout", "-q", "--detach", "main", check=False)
