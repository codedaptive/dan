# codechi:test zit
import errno
import json
import plistlib
from types import SimpleNamespace

import pytest
from dan.model.jobs import OLD_PREFIX, PREFIX
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.runtime.api_resume.activity import _last_activity
from dan.runtime.api_resume.builds import _remove_merged_unit, _sweep_tree, _unit_candidate
from dan.runtime.api_resume.cleanup import sweep_land_tmp, sweep_scratchpads
from dan.runtime.api_resume.settings import LAND_TMP_AGE_HOURS
from dan.runtime.api_resume.wake import cmd_wake, cron_lock, run_elsewhere
from dan.runtime.doors import accept
from dan.runtime.doors.push import warm_exchange
from dan.runtime.registry import Registry
from dan.runtime.supervisor import Supervisor


@pytest.mark.parametrize("route", ["cron-wake", "wake-launch", "sweep-accepted", "push-warm"])
def test_children_carry_manifest(runtime_session, shared_files, tmp_path, route):
    ports = runtime_session.ports
    manifest = tmp_path / "team.toml"
    shared_files.ensure_folder(tmp_path)
    shared_files.write_text(manifest, f'product = "p"\nrepo = "{tmp_path}/repo"\nbase = "main"\n'
                                     f'worktree_root = "{tmp_path}/root"\nrepo_name = "repo"\n'
                                     '[env]\nMOOT_SWIFT_XCODE = "1"\n')
    t = runtime_session.Team(manifest)
    key = env_name("CODETEAM_MANIFEST")
    ports.env.pop(key, None)
    ports.proc.env.pop(key, None)
    for program in (ports.python, "/bin/sh", "nice"):
        ports.proc.programs[program] = lambda request: (0, Result(0))
    shared_files.ensure_folder(t.home)
    shared_files.write_text(t.team_file, json.dumps({"lanes": {"runtime": {"path": "runtime"}}}))

    if route == "cron-wake":
        shared_files.ensure_folder(t.home / "v2")
        shared_files.write_text(t.home / "v2/up", "")
        ports.proc.env = ports.env
        ports.arguments = lambda: ["wake", str(manifest)]
        runtime_session.main()
        argv = (ports.python, str(ports.checkout / "v2/bin/codeteam2"), "ensure-loop", str(t.manifest))
    elif route == "wake-launch":
        shared_files.write_text(t.home / "registry.json", json.dumps({"orc": {"state": "asleep"}}))
        shared_files.ensure_folder(t.inbox("orc"))
        shared_files.write_text(t.inbox("orc") / "message.json", json.dumps({"to": "orc"}))
        cmd_wake(runtime_session, t, SimpleNamespace(plan=False))
        argv = ("/bin/sh", "-c", f"{t.cmd('launch')} orc")
    elif route == "sweep-accepted":
        accept.start_sweep(ports, t, "runtime")
        argv = (ports.python, str(ports.checkout / "bin/codeteam"), "sweep-accepted",
                str(t.manifest), "--lane", "runtime")
    else:
        shared_files.ensure_folder(t.ex_wt())
        warm_exchange(runtime_session, t, "runtime")
        argv = ("nice", "-n", "10", "make", "--no-print-directory", "warm-build")

    assert [p.invocation.env.get(key) for p in ports.proc.processes.values() if p.invocation.argv == argv] == [str(t.manifest)]


@pytest.mark.parametrize("prefix", ["dan-proof-", "dan-zit-", "dan-base-reds-", "dan-tool-check-"])
@pytest.mark.parametrize("state", ["asleep", "running"], ids=["asleep", "running"])
def test_scratchpad_sweep_keeps_tool_check_trees(runtime_session, shared_files, tmp_path, state, prefix):
    manifest = tmp_path / "team.toml"
    shared_files.ensure_folder(tmp_path)
    shared_files.write_text(manifest, f'product = "p"\nrepo = "{tmp_path}/repo"\nbase = "main"\n'
                                     f'worktree_root = "{tmp_path}/root"\nrepo_name = "repo"\n')
    t = runtime_session.Team(manifest)
    shared_files.ensure_folder(t.home)
    shared_files.write_text(Registry.registry_file(t), json.dumps({"runtime": {"state": state}}))
    shared_files.write_text(t.sessions_file, json.dumps({"runtime": {}}))
    ports = runtime_session.ports
    ports.process_tools = lambda: Supervisor(ports)
    ports.proc.programs["pgrep"] = lambda request: (0, Result(1))
    pad = t.scratchpad("runtime")
    protected = pad / f"{prefix}abc123"
    shared_files.ensure_folder(protected)
    shared_files.write_text(protected / "file", "data")
    shared_files.write_text(pad / "old-notes", "data")
    shared_files.clock.sleep(6 * 3600 + 1)

    sweep_scratchpads(runtime_session, t, {"lanes": {"runtime": {}}}, False)

    assert not shared_files.exists(pad / "old-notes")
    assert shared_files.is_dir(protected)
    assert shared_files.exists(protected / "file")


def test_scratchpad_sweep_logs_removal_fault(runtime_session, shared_files, tmp_path, monkeypatch):
    manifest = tmp_path / "team.toml"
    shared_files.ensure_folder(tmp_path)
    shared_files.write_text(manifest, f'product = "p"\nrepo = "{tmp_path}/repo"\nbase = "main"\n'
                                     f'worktree_root = "{tmp_path}/root"\nrepo_name = "repo"\n')
    t = runtime_session.Team(manifest)
    shared_files.ensure_folder(t.home)
    shared_files.write_text(Registry.registry_file(t), json.dumps({"runtime": {"state": "running"}}))
    shared_files.write_text(t.sessions_file, json.dumps({"runtime": {}}))
    pad = t.scratchpad("runtime")
    blocked = pad / "blocked"
    shared_files.ensure_folder(blocked)
    shared_files.write_text(blocked / "file", "data")
    shared_files.write_text(pad / "old-notes", "data")
    shared_files.clock.sleep(6 * 3600 + 1)
    remove_tree = shared_files.remove_tree

    def fail_blocked(path):
        if path == blocked:
            raise OSError(errno.EACCES, "permission denied", str(path))
        remove_tree(path)

    monkeypatch.setattr(shared_files, "remove_tree", fail_blocked)
    sweep_scratchpads(runtime_session, t, {"lanes": {"runtime": {}}}, False)

    assert not shared_files.exists(pad / "old-notes")
    log = runtime_session.home() / ".local/state/code-chi/tool-faults.log"
    lines = shared_files.read_text(log).splitlines() if shared_files.exists(log) else []
    assert len(lines) == 1
    assert str(blocked) in lines[0]


@pytest.mark.parametrize("dry", [True, False])
def test_old_entries_go_and_fresh_ones_and_locks_stay(runtime_session, shared_files, tmp_path, dry, capsys):
    folder = tmp_path / "land/tmp"
    shared_files.ensure_folder(folder / "tree")
    for name in ("old", "tree/input", "build.lock"):
        shared_files.write_text(folder / name, "data")
    shared_files.clock.sleep(3600 * LAND_TMP_AGE_HOURS + 1)
    shared_files.write_text(folder / "fresh", "fresh")
    sweep_land_tmp(runtime_session, SimpleNamespace(root=tmp_path), dry)
    assert shared_files.exists(folder / "fresh")
    assert shared_files.exists(folder / "build.lock")
    assert shared_files.exists(folder / "tree/input") == dry
    assert shared_files.exists(folder / "old") == dry
    assert ("would clear 2" if dry else "cleared 2") in capsys.readouterr().out


def test_cron_lock_excludes_other_jobs_until_closed(runtime_session, tmp_path):
    team = SimpleNamespace(home=tmp_path)
    held = cron_lock(runtime_session, team)
    assert cron_lock(runtime_session, team, wait=False) is None
    held.close()
    again = cron_lock(runtime_session, team, wait=False)
    assert again is not None
    again.close()


def test_accepted_sweep_repeats_once_when_another_request_arrives(runtime_session, tmp_path, shared_files, monkeypatch):
    t = SimpleNamespace(home=tmp_path, team_file=tmp_path / "team.json")
    shared_files.write_text(t.team_file, '{"lanes": {}}')
    args = SimpleNamespace(dry_run=False)
    passes = []

    def sweep(session, team, record, dry_run, only_lane):
        passes.append(only_lane)
        if len(passes) == 1:
            accept.cmd_sweep_accepted(session, team, args)
            accept.cmd_sweep_accepted(session, team, args)
    monkeypatch.setattr(accept, "sweep_landed_worktrees", sweep)
    accept.cmd_sweep_accepted(runtime_session, t, args)
    assert passes == ["", ""]
    assert not shared_files.exists(tmp_path / "sweep-accepted.again")


@pytest.mark.parametrize("prefix", [PREFIX, OLD_PREFIX])
@pytest.mark.parametrize("same", ["tool", "manifest", "neither"])
def test_cron_uses_manifest_of_record(runtime_session, shared_files, prefix, same):
    ports = runtime_session.ports
    manifest = ports.checkout / "teams/t.toml"
    tool = ports.checkout if same == "tool" else ports.checkout / "other"
    target = str(manifest) if same == "manifest" else "/other/teams/t.toml"
    shared_files.ensure_folder(ports.agents)
    shared_files.write_text(ports.agents / f"{PREFIX}.codeteam-land.t.plist", "unreadable")
    shared_files.write(ports.agents / f"{prefix}.codeteam-land.t.plist",
                       plistlib.dumps({"ProgramArguments": [str(tool / "bin/codeteam-land"), target]}))
    assert run_elsewhere(ports, SimpleNamespace(manifest=manifest)) == (target if same == "neither" else None)


@pytest.mark.parametrize("count,edited", [(499, True), (500, False)])
def test_last_activity_caps_all_status_lines(runtime_session, tmp_path, shared_files, count, edited):
    ports = runtime_session.ports
    shared_files.write_text(tmp_path / ".git", "gitdir: example")
    first = ports.clock.now()
    ports.clock.sleep(10)
    shared_files.write_text(tmp_path / "edited", "body")
    status = (" D missing\n" * count + " M edited\n").encode()
    ports.proc.programs["git"] = lambda r: (0, Result(0, b"0" if r.argv[3] == "log" else status))
    assert _last_activity(ports, tmp_path) == (first + 10 if edited else first)


@pytest.mark.parametrize("record,held", [
    ("queued", True), ("held", True), ("landed", True), ("retired", True), ("joined", True),
    ("bounce", True), ("edited", False), ("stalled", True), ("open", False), ("missing", False),
])
def test_landing_holds_until_new_activity(runtime_session, tmp_path, shared_files, record, held):
    folder, tree = tmp_path / "land/wo", tmp_path / "wo/cli/task"
    shared_files.ensure_folder(folder)
    shared_files.ensure_folder(tree)
    if record in ("landed", "retired"):
        shared_files.write_text(folder / f"task.{record}.json", "{}")
    elif record != "missing":
        shared_files.write_text(folder / "task.json", json.dumps({record: True}))
    if record in ("bounce", "edited", "stalled"):
        shared_files.write_text(folder / "task.bounce.txt", "conflict")
        if record == "edited":
            shared_files.clock.sleep(1)
            shared_files.write_text(tree / ".git", "new checkout")
        runtime_session.ports.proc.programs["git"] = lambda req: (0, Result(0))
        if record == "stalled":
            shared_files.clock.sleep(1)
            runtime_session.ports.proc.programs["git"] = lambda req: (30, Result(0))
    assert runtime_session._landing_holds(SimpleNamespace(root=tmp_path), tree) is held


@pytest.mark.parametrize("approved,standing,locked,enabled,expected", [
    (True, True, False, True, True), (False, True, False, True, False),
    (True, False, False, True, False), (True, True, True, True, False),
    (True, True, False, False, False),
])
def test_unit_sweep_protects_open_or_uncheckable_units(runtime_session, tmp_path, shared_files,
                                                        approved, standing, locked, enabled, expected):
    lane = tmp_path / "lane"
    if standing:
        shared_files.ensure_folder(lane)
    team = {"features": {"feature": {"approved": approved}}}
    assert _unit_candidate(runtime_session.ports, team, lane, str(tmp_path / "unit"),
                           "unit/lane/feature", locked, enabled) is expected


@pytest.mark.parametrize("name,branch,removed", [
    ("unit-x", "unit/z/feature", True),
    ("agent-a123", "worktree-agent-a123", False),
], ids=["merged-unit", "agent-worktree"])
def test_remove_merged_unit(runtime_session, tmp_path, shared_files, capsys, name, branch, removed):
    t = SimpleNamespace(repo=tmp_path / "repo", repo_name="repo", target="main",
                        lane_dir=lambda lane: tmp_path / "workcrews" / lane)
    team = {"lanes": {"z": {}}, "features": {"feature": {"approved": True}}}
    shared_files.ensure_folder(t.lane_dir("z") / "repo-main-z")
    path = t.lane_dir("z") / name
    shared_files.ensure_folder(path)
    shared_files.write_text(path / ".git", "gitdir: example")
    ports = runtime_session.ports
    ports.clock.sleep(10)
    ports.state.cwds = []
    calls = []

    def git(request):
        calls.append(list(request.argv))
        return 0, Result(0)

    ports.proc.programs["git"] = git
    rp = str(ports.files.resolve(path))
    result = _remove_merged_unit(runtime_session, t, team, path, rp, "z", branch,
                                 False, True, ports.clock.now(), False)
    assert result is removed
    assert [c[3:] for c in calls if c[3:5] == ["worktree", "remove"]] == (
        [["worktree", "remove", "--force", rp]] if removed else []
    )
    if not removed:
        assert shared_files.is_dir(path)
        assert not any(c[3:5] == ["branch", "-D"] for c in calls)
        assert "  z: left agent-a123 (agent worktree)" in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("busy", [False, True])
def test_work_order_sweep_only_clears_idle_builds(runtime_session, tmp_path, shared_files, busy):
    path = tmp_path / "wo/A/task"
    build = path / ".build/debug"
    shared_files.ensure_folder(build)
    shared_files.write_text(build / "obj", "obj")
    ports = runtime_session.ports
    ports.clock.sleep(3 * 3600)
    ports.state.cwds = [str(build)] if busy else []
    ports.proc.programs["git"] = lambda request: (0, Result(0))
    _sweep_tree(runtime_session, SimpleNamespace(repo=tmp_path), {}, path, str(path), None,
                True, None, "wo/A/task", False, False, 1, False)
    assert shared_files.exists(build / "obj") is busy
    assert shared_files.is_dir(path)
