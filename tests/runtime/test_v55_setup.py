import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.process import Result
from dan.runtime.init.checks import repo_access_missing
from dan.runtime.init.provision import add_docs_seat, install_catalog, run_land_entries
from dan.runtime.lane_sync import sync_lanes_command


@pytest.mark.parametrize("failure,reason", [("origin", "no origin"), ("listing", "not reachable (offline)"),
                                            ("gh", "not installed"), ("auth", "not authenticated"), ("", None)])
def test_repo_access_missing(runtime_session, tmp_path, failure, reason):
    ports = runtime_session.ports
    ports.which = lambda name: None if failure == "gh" else name
    def git(call):
        if call.argv[3] == "remote":
            return 0, Result(int(failure == "origin"), b"remote")
        return 0, Result(int(failure == "listing"), stderr=b"offline\nextra")
    ports.proc.programs["git"] = git
    ports.proc.programs["gh"] = lambda call: (0, Result(int(failure == "auth")))
    result = repo_access_missing(ports, SimpleNamespace(repo=tmp_path, repo_name="demo"))
    if reason:
        assert reason in result
    else:
        assert result is None


@pytest.mark.parametrize("case", ["bundle", "missing", "failed", "installed"])
def test_install_catalog(runtime_session, tmp_path, shared_files, case):
    ports = runtime_session.ports
    ports.expand = runtime_session.expand
    team = SimpleNamespace(claude_source=None, manifest=tmp_path / "demo.toml", root=tmp_path)
    if case == "bundle":
        shared_files.ensure_folder(ports.checkout / "agents-bundle")
    generator = tmp_path / "dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
    if case in ("failed", "installed"):
        shared_files.ensure_folder(generator.parent)
        shared_files.write_text(generator, "")
    def generate(request):
        assert request.argv[1:] == ("-I", str(generator), "demo", "--install", str(tmp_path))
        return 0, Result(int(case == "failed"), stderr=b"more\nlast error\n")
    ports.proc.programs[ports.python] = generate
    if case in ("missing", "failed"):
        with pytest.raises(SystemExit, match="last error" if case == "failed" else "no catalog generator"):
            install_catalog(runtime_session, team)
    else:
        install_catalog(runtime_session, team)
    assert len(ports.proc.processes) == int(case in ("failed", "installed"))


@pytest.mark.parametrize("case", ["new", "existing", "configured", "present"])
def test_add_docs_seat(runtime_session, shared_files, tmp_path, case):
    manifest = tmp_path / "t.toml"
    shared_files.write_text(manifest, 'product = "demo"\n')
    data = {"land": {"v55": True}, "seats": {"docs": "Scribe"} if case == "configured" else {}}
    assistants = {"Other": {"agent": "docs"}} if case == "present" else {}
    team = SimpleNamespace(manifest=manifest, m=data, assistants=assistants)
    add_docs_seat(runtime_session.ports, team, case != "existing")
    text = shared_files.read_text(manifest)
    if case in ("present", "existing"):
        assert text == 'product = "demo"\n'
    else:
        name = "Scribe" if case == "configured" else "Docs"
        assert assistants[name] == {"name": name, "agent": "docs", "tier": "design"}
        assert f'name = "{name}"\nagent = "docs"\ntier = "design"' in text


@pytest.mark.parametrize("failure", ["unknown", "other", ""])
def test_land_entry_order(runtime_session, tmp_path, failure):
    ports = runtime_session.ports
    team = SimpleNamespace(m={"land": {"enabled": True, "v55": True}}, manifest=tmp_path / "team.toml")
    calls = []
    def land(request):
        calls.append(" ".join(request.argv[2:]))
        if failure and calls[-1] == "install-hook":
            return 0, Result(2, stderr=b"invalid choice: 'install-hook'" if failure == "unknown" else b"no access")
        return 0, Result(0)
    ports.proc.programs["/tools/bin/codeteam-land"] = land
    if failure == "other":
        with pytest.raises(SystemExit, match="no access"):
            run_land_entries(runtime_session, team)
        assert calls == ["ensure-ccwuji", "install-hook"]
    else:
        pending = run_land_entries(runtime_session, team)
        assert calls == ["ensure-ccwuji", "install-hook", "alpha-install", "service install"]
        assert pending == ([f"/tools/bin/codeteam-land {team.manifest} install-hook"] if failure else [])


def test_sync_lanes_preserves_unmatched_and_removes_stale_checks(runtime_session, tmp_path, shared_files):
    team = SimpleNamespace(team_file=tmp_path / "team.json", m={}, base="main")
    runtime_session.discover_lanes = lambda t, base: {"app": {"path": "new", "owns": ["A"]}, "extra": {"path": "extra"}}
    record = {"lanes": {"app": {"path": "old", "owns": ["src/old"], "jin_checks": {"unit": ["old"]}}, "other": {"path": "kept"}}}
    runtime_session.save_json(team.team_file, record)
    runtime_session.sync_lanes(team, record)
    lanes = runtime_session.load_json(team.team_file, {})["lanes"]
    assert lanes == record["lanes"]
    assert set(lanes) == {"app", "other"} and lanes["other"] == {"path": "kept"}
    assert lanes["app"]["owns"] == ["A"]
    assert lanes["app"]["path"] == "new" and "jin_checks" not in lanes["app"]


def test_failed_discovery_names_manifest():
    def fail(team, base):
        raise SystemExit("missing base")
    with pytest.raises(SystemExit, match="sync-lanes: cannot read the lanes of demo.toml: missing base"):
        sync_lanes_command(SimpleNamespace(base="main"), "demo.toml", fail, pytest.fail, pytest.fail)


@pytest.mark.parametrize("guard", [True, False])
def test_bundle_keeps_settings_and_installs_each_hook_once(runtime_session, team, shared_files, tmp_path, guard):
    bundle, dst = tmp_path / "bundle", tmp_path / "claude"
    shared_files.ensure_folder(bundle / "hooks")
    shared_files.ensure_folder(dst)
    hook = {"event": "SessionStart", "matcher": None, "timeout": 10, "script": "start.py"}
    spec = {"env": {"MODE": "team"}, "hooks": [hook], "guard_hooks": [dict(hook, script="guard.py")]}
    shared_files.write_text(bundle / "hooks/settings.json", json.dumps(spec))
    shared_files.write_text(dst / "settings.json", '{"env":{"USER_OPT":"kept"}}')
    team.m = {"zone_guard": guard}
    for _ in range(2):
        runtime_session.bundle_settings(team, bundle, dst)
    saved = json.loads(shared_files.read_text(dst / "settings.json"))
    assert saved["env"] == {"MODE": "team", "USER_OPT": "kept"}
    commands = [g["hooks"][0]["command"] for g in saved["hooks"]["SessionStart"]]
    assert commands == [f"/python /tools/share/claude-hooks/{name}" for name in
                        (["start.py", "guard.py"] if guard else ["start.py"])]


def test_bundle_replaces_only_recorded_names(runtime_session, tmp_path, shared_files):
    source, dst = tmp_path / "source", tmp_path / "rules"
    shared_files.ensure_folder(dst)
    shared_files.write_text(source, "{{team}}")
    for name in ("old", "local", "removed"):
        shared_files.write_text(dst / name, "previous")
    sources = dict.fromkeys(("new", "local", "old"), source)
    placed = runtime_session.sync_bundle_folder(sources, dst, ["old", "removed"],
                                                lambda text: text.replace("{{team}}", "demo"))
    assert placed == ["new", "old"]
    assert all(shared_files.read_text(dst / name) == "demo" for name in placed)
    assert shared_files.read_text(dst / "local") == "previous"
    assert not shared_files.exists(dst / "removed")


def test_relink_creates_managed_session_folders_only(runtime_session, team, shared_files, tmp_path):
    team.tiers = lambda: ["exchange"]
    team.tier_wt = team.tier_dir = lambda name: tmp_path / name
    team.assistants = {"Kong": {}, "outside": {}}
    team.managed = lambda name: name == "Kong"
    team.tier_of = lambda name: "exchange"
    team.assistant_cwd = lambda name: tmp_path / name
    runtime_session.ports.mkdir = lambda path, **kw: shared_files.ensure_folder(path)
    runtime_session.provision_claude = Mock(return_value=True)
    runtime_session.relink_claude(team, {"lanes": {}})
    runtime_session.provision_claude.assert_called_once_with(
        team, tmp_path / "Kong", tmp_path / "exchange/agent-memory", quiet=True)
    assert shared_files.is_dir(tmp_path / "Kong")
    assert not shared_files.exists(tmp_path / "outside")
    assert not shared_files.exists(tmp_path / "exchange")


@pytest.mark.parametrize("with_zwt, land_v55, expected", [
    pytest.param(True, True, ("standing/two/beta", "standing/one/alpha", "zwt/a", "zwt/b"), id="zone-folders"),
    pytest.param(False, True, ("standing/two/beta", "standing/one/alpha"), id="no-zone-folder"),
    pytest.param(True, False, ("standing/two/beta", "standing/one/alpha"), id="v55-disabled"),
])
def test_zone_folders(runtime_session, shared_files, tmp_path, with_zwt, land_v55, expected):
    if with_zwt:
        shared_files.ensure_folder(tmp_path / "zwt/b")
        shared_files.ensure_folder(tmp_path / "zwt/a")
        shared_files.touch(tmp_path / "zwt/plain-file")
    team = SimpleNamespace(root=tmp_path, m={"land": {"v55": land_v55}})
    runtime_session.lane_wt = lambda t, name, rec: t.root / "standing" / rec["folder"] / name
    lanes = {"beta": {"folder": "two"}, "alpha": {"folder": "one"}}
    assert runtime_session.zone_folders(team, lanes) == [tmp_path / path for path in expected]


@pytest.mark.parametrize("lane,identifier", [({"path": ".", "owns": ["bin/x"]}, "bin/x"),
                                              ({"path": "crates/gitio"}, "crates/gitio")])
def test_sync_refuses_nameless_checks_before_writing(runtime_session, shared_files, tmp_path, lane, identifier):
    manifest = {"land": {"root_files": ["jin.toml"]}, "lanes": [dict(lane, jin_checks={"unit": ["u"]})]}
    team = SimpleNamespace(team_file=tmp_path / "team.json", m=manifest, base="main")
    record = {"lanes": {"app": {"owns": ["old"]}}}
    runtime_session.save_json(team.team_file, record)
    before = shared_files.read_bytes(team.team_file)
    with pytest.raises(SystemExit) as exc:
        runtime_session.sync_lanes(team, record)
    assert identifier in str(exc.value) and "name" in str(exc.value)
    assert shared_files.read_bytes(team.team_file) == before
