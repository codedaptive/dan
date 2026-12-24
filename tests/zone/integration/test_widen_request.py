# codechi:test zit
"""Request widening uses the pre-run tree and treats land failures as advisory."""
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.paths.argv import argv_batches
from dan.paths.env_name import env_name
from dan.testing.zone import fake_tree
from dan.zone.widen_request import widen_request, widen_state

FOLDER = Path("/virtual/request-42")
MANIFEST = "/virtual/team.toml"


def test_argv_batches():
    assert argv_batches([]) == []
    assert argv_batches(["é", "a", "huge path", "b"], budget=5) == [["é", "a"], ["huge path"], ["b"]]


@pytest.fixture
def request_tree(zone_ports, tmp_path):
    p = zone_ports
    root = tmp_path / "team/wo/z/request-42"
    fake_tree(p.files, tmp_path, {
        "team/wo/z/request-42/.git": "gitdir: ../../../../gitdirs/request-42\n",
        "team/land/wo/request-42.json": "invalid json",
        "m/team.toml": '[land]\nhistory = "ccwuji"\n',
    })
    p.files.ensure_folder(tmp_path / "gitdirs/request-42")
    p.env = {env_name("CODETEAM_MANIFEST"): str(tmp_path / "m/team.toml"), "HOME": str(tmp_path)}
    p.expand = lambda path: str(tmp_path / path[2:]) if path.startswith("~/") else path
    p.git.init(str(root))
    return root, tmp_path / "m/team.toml"


def observe_land(p, root, manifest, *, check=1, result=Result(0)):
    command = [str(p.root / "bin/codeteam-land"), str(manifest), "folder-widen", root.name, "--tree", str(root)]
    calls = []
    run = p.proc.run

    def observe(argv, **kw):
        checking = argv[-1] == "--check"
        assert argv == command + (["--check"] if checking else [])
        assert kw == {"capture": "both" if checking else "stdout", "stdin": None, "env": p.env}
        assert kw["env"] is not p.env
        calls.append("check" if checking else "widen")
        return run(argv, **kw)

    def land(call):
        answer = check if call.argv[-1] == "--check" else result
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            answer = Result(answer, b"check output\n")
        return 0, answer() if callable(answer) else answer

    p.proc.run = observe
    p.proc.programs[command[0]] = land
    return calls


@pytest.mark.parametrize("root, environ", [
    (FOLDER, {}),
    (FOLDER, {env_name("CODETEAM_MANIFEST"): ""}),
    (FOLDER, {env_name("CODETEAM_MANIFEST"): MANIFEST, env_name("CODETEAM_LANDING"): "1"}),
    (Path("/virtual/other"), {env_name("CODETEAM_MANIFEST"): MANIFEST}),
], ids=["missing-manifest", "empty-manifest", "landing", "non-jj-folder"])
def test_skipped_roots_and_environments_do_not_run(root, environ, zone_ports):
    fake_tree(zone_ports.files, Path("/virtual"), {"team.toml": "", "request-42/.git": ""})
    zone_ports.proc.run = pytest.fail
    assert widen_request(root, environ, ports=zone_ports) is None
    assert not zone_ports.proc.processes


@pytest.mark.parametrize("extra, stdout, home_call", [
    pytest.param({"EXAMPLE": "value"}, "", None, id="copied-environment"),
    pytest.param({env_name("CODETEAM_LANDING"): "0"}, "folder widened\n", None, id="landing-zero-stdout-printed"),
    pytest.param({}, "", 0, id="home-manifest-check"),
    pytest.param({}, "", 1, id="home-manifest-widen"),
])
def test_invokes_land_with_exact_arguments_and_copied_environment(capsys, extra, stdout, home_call, request_tree, zone_ports):
    root, manifest = request_tree
    zone_ports.env.update(extra)
    if home_call is not None:
        zone_ports.env[env_name("CODETEAM_MANIFEST")] = "~/m/team.toml"
    calls = observe_land(zone_ports, root, manifest, result=Result(0, stdout.encode()))
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == ["check", "widen"]
    if home_call is not None:
        assert list(zone_ports.proc.processes.values())[home_call].invocation.argv[1] == str(manifest)
    assert capsys.readouterr() == (stdout, "")


@pytest.mark.parametrize("outcome, should_widen", [
    pytest.param(0, False, id="nothing-missing"),
    pytest.param(1, True, id="paths-missing"),
    pytest.param(2, True, id="check-failed"),
    pytest.param(ProcessError("cannot start check"), True, id="check-os-error"),
])
def test_check_outcomes(capsys, request_tree, zone_ports, outcome, should_widen):
    root, manifest = request_tree
    calls = observe_land(zone_ports, root, manifest, check=outcome, result=Result(0, b"folder widened\n"))
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == (["check", "widen"] if should_widen else ["check"])
    assert capsys.readouterr() == ("folder widened\n" if should_widen else "", "")
    assert not zone_ports.files.exists(zone_ports.root / "gitdirs/request-42/codeteam-widen.json")


def test_default_runner_is_proc(request_tree, zone_ports):
    root, manifest = request_tree
    calls = observe_land(zone_ports, root, manifest)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == ["check", "widen"]
    assert len(zone_ports.proc.processes) == 2


@pytest.mark.parametrize("ticket, verified, expected_calls", [
    pytest.param("20990101-000000-abcdef", False, ["check", "widen"], id="bare"),
    pytest.param("", False, ["check", "widen"], id="empty"),
    pytest.param("20990101-000000-abcdef", True, [], id="verified"),
])
def test_build_ticket_widens_unless_verified(request_tree, zone_ports, live_zone_pid, ticket, verified, expected_calls):
    root, manifest = request_tree
    zone_ports.env[env_name("CODETEAM_BUILDQ_TICKET")] = ticket
    if verified:
        zone_ports.files.ensure_folder(zone_ports.queue)
        zone_ports.files.write_atomic(zone_ports.queue / f"{ticket}.json", json.dumps({
            "ticket": ticket, "kind": "test", "state": "running", "pid": 42, "fallback": True,
            "pid_stamp": zone_ports.clock.now(),
        }))
    calls = observe_land(zone_ports, root, manifest)
    processes = set(zone_ports.proc.processes)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == expected_calls
    assert len(set(zone_ports.proc.processes) - processes) == len(expected_calls)


@pytest.mark.parametrize("git_kind", ["touch", "mkdir"])
def test_git_request_folder_history(tmp_path, zone_ports, git_kind, monkeypatch):
    root = tmp_path / "request-42"
    manifest = tmp_path / "team.toml"
    zone_ports.files.ensure_folder(root)
    if git_kind == "touch":
        zone_ports.files.write_atomic(root / ".git", "")
    else:
        zone_ports.files.ensure_folder(root / ".git")
    zone_ports.files.write_atomic(manifest, '[land]\nhistory = "ccwuji"\n')
    zone_ports.env = {env_name("CODETEAM_MANIFEST"): str(manifest)}
    monkeypatch.setattr("dan.zone.widen_request.widen_needed", pytest.fail)
    calls = observe_land(zone_ports, root, manifest)
    widen_request(root, zone_ports.env, ports=zone_ports)
    assert calls == ["widen"]


@pytest.mark.parametrize("initial, boundary, check_exit, merge_parents, expected_calls", [
    pytest.param("match", True, 1, False, [], id="matching-record"),
    pytest.param("missing", True, 1, False, ["check", "widen"], id="missing-record-boundary"),
    pytest.param("missing", False, 1, False, ["check", "widen"], id="missing-record-base"),
    pytest.param("own", True, 1, False, ["check", "widen"], id="own-files-changed"),
    pytest.param("manifest", True, 1, False, ["check", "widen"], id="manifest-changed"),
    pytest.param("commit", True, 1, False, ["check", "widen"], id="commit-changed"),
    pytest.param("own", True, 0, False, ["check"], id="check-nothing-missing"),
    pytest.param("missing", True, 1, True, ["check", "widen"], id="set-member-excludes-partner"),
])
def test_ccwuji_widen_record(initial, boundary, check_exit, merge_parents, expected_calls,
                             request_tree, zone_ports, tmp_path, capsys):
    root, manifest = request_tree
    files, git, repo = zone_ports.files, zone_ports.git, str(root)
    tree = git.working(repo).files

    def commit(path):
        tree[path] = b"added"
        git.stage(repo)
        return git.commit(repo, path)

    base = commit("wrong-base.py")
    git.create_branch(repo, "zone/z", base)
    land = {"base": "unresolvable" if boundary else base}
    if boundary:
        land["zone_boundary"] = base
    if merge_parents:
        partner = commit("partner.py")
        land["merge_parents"] = ["unused", partner]
    files.write_atomic(tmp_path / "team/land/wo/request-42.json", json.dumps(land))
    commit("a.py")
    tip = commit("shared.py")
    tree.update({"shared.py": b"modified", "z.py": b"new"})
    record = tmp_path / "gitdirs/request-42/codeteam-widen.json"
    now = {"own_files": ["a.py", "shared.py", "z.py"],
           "manifest": "35b2bb842e57be7c65ec27af28397957140e2f6730230375a72bd615bf474f0a", "commit": tip}
    previous = dict(now)
    if initial == "own":
        previous["own_files"] = ["a.py", "shared.py"]
    elif initial == "commit":
        previous["commit"] = base
    elif initial == "manifest":
        previous["manifest"] = "0" * 64
    if initial != "missing":
        files.write_atomic(record, json.dumps(previous))
        before = files.info(record).mtime_ns
        inode = files.info(record).inode
        zone_ports.clock.sleep(1)

    def land():
        commit("after-widen.py")
        return Result(0)

    calls = observe_land(zone_ports, root, manifest, check=check_exit, result=land)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == expected_calls
    assert capsys.readouterr() == ("", "")
    if "widen" in expected_calls:
        assert json.loads(files.read_text(record)) == now
        if initial != "missing":
            assert files.info(record).inode == inode
    else:
        assert json.loads(files.read_text(record)) == previous
        assert files.info(record).mtime_ns == before


@pytest.mark.parametrize("outcome, tail", [
    pytest.param(ProcessError("cannot start child"), "cannot start child", id="os-error"),
    pytest.param(Result(7),
                 "exit 7 (the widen's stderr is above)", id="exit-7"),
    pytest.param(Result(3),
                 "exit 3 (the widen's stderr is above)", id="exit-3"),
])
def test_failure_prints_one_stderr_line_without_raising(capsys, request_tree, zone_ports, outcome, tail):
    root, manifest = request_tree
    calls = observe_land(zone_ports, root, manifest, result=outcome)
    assert widen_request(root, zone_ports.env, ports=zone_ports) is None
    assert calls == ["check", "widen"]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"zone-tool: request folder not widened: {tail}\n"


def test_unreadable_manifest_skips_history_and_widen(zone_ports, monkeypatch):
    read = Mock(wraps=zone_ports.files.read_manifest)
    zone_ports.files.read_manifest = read
    monkeypatch.setattr("dan.zone.widen_request.team_history", pytest.fail)
    zone_ports.proc.run = pytest.fail
    widen_request(FOLDER, {env_name("CODETEAM_MANIFEST"): MANIFEST}, ports=zone_ports)
    read.assert_called_once_with(MANIFEST)


@pytest.mark.parametrize("case,expected", [
    ("matching", 0),
    ("own-file", 1),
    ("manifest", 1),
    ("commit", 1),
])
def test_widen_once(request_tree, zone_ports, case, expected):
    root, manifest = request_tree
    git, repo = zone_ports.git, str(root)
    tree = git.working(repo).files
    tree["pkg/a.py"] = b"value = 1\n"
    git.stage(repo)
    base = git.commit(repo, "initial")
    zone_ports.files.write_atomic(zone_ports.root / "team/land/wo/request-42.json", json.dumps({"base": base}))
    calls = observe_land(zone_ports, root, manifest)
    if case == "commit":
        tree["pkg/a.py"] = b"value = 2\n"
    widen_request(root, zone_ports.env, ports=zone_ports)
    assert calls == ["check", "widen"]
    if case == "own-file":
        tree["pkg/new.py"] = b"new = True\n"
    elif case == "manifest":
        zone_ports.files.append(manifest, "# changed\n")
    elif case == "commit":
        git.stage(repo)
        git.commit(repo, "edit a")
    calls.clear()
    widen_request(root, zone_ports.env, ports=zone_ports)
    assert calls.count("widen") == expected
    if case == "matching":
        assert calls == []


@pytest.mark.parametrize("case, expected", [
    ("rebased", ["own"]),
    ("folder-zone", ["own"]),
    ("no-zone-ref", ["own", "zone"]),
    ("joined", ["own", "zone"]),
    ("head-in-zone", ["own", "zone"]),
    ("partner-merge", ["own"]),
    ("unknown-ancestry", ["own"]),
])
def test_own_boundary(request_tree, zone_ports, case, expected):
    root, _ = request_tree
    git, repo = zone_ports.wuji_git, str(root)

    def commit(path):
        git.working(repo).files[path] = b"new"
        git.stage(repo)
        return git.commit(repo, path)

    base, zone, head = commit("base"), commit("zone"), commit("own")
    info = {"zone_boundary": base, "zone": "lane"}
    if case == "folder-zone":
        del info["zone"]
    if case == "joined":
        info["joined"] = False  # The key's presence is sufficient.
    if case == "partner-merge":
        info["zone_boundary"], zone = zone, base
    if case == "unknown-ancestry":
        info["zone_boundary"] = "no-such-revision"
    if case != "no-zone-ref":
        git.create_branch(repo, "zone/" + info.get("zone", "z"), head if case == "head-in-zone" else zone)
    zone_ports.files.write_text(root.parents[2] / "land/wo/request-42.json", json.dumps(info))
    assert widen_state(root, ports=zone_ports)[1]["own_files"] == expected
