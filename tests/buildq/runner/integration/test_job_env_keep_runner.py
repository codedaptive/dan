# codechi:test zit
import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest

from dan.adapters.files import LocalFiles
from dan.buildq.queue import Queue, store_job
from dan.buildq.runner.runner import Runner
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.buildq import child, job


@pytest.mark.parametrize("env, expected, dropped, config, override, warning", [
    pytest.param(
        {"ANTHROPIC_AUTH_TOKEN": "sensitive-value-one", "AA_API_KEY": "sensitive-value-two", "MOOT_VM_PASS": "sensitive-value-three",
         "PATH": "/bin", "ZONE_KEY_DIRS": "dirs", "SSH_AUTH_SOCK": "sock", "GIT_AUTHOR_NAME": "name"},
        {"PATH": "/bin", "ZONE_KEY_DIRS": "dirs", "SSH_AUTH_SOCK": "sock", "GIT_AUTHOR_NAME": "name"},
        ["AA_API_KEY", "ANTHROPIC_AUTH_TOKEN", "MOOT_VM_PASS"], None, False, None, id="unlisted-secrets"),
    pytest.param(
        {"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "X_KEYCHAIN_LIVE": "private-keychain-value",
         "MOOT_LIVE": "2", "AA_API_KEY": "private-api-value"},
        {"ZONE_TEST_KEY_VARS": "X_KEYCHAIN_LIVE MOOT_LIVE", "MOOT_LIVE": "2"},
        ["AA_API_KEY", "X_KEYCHAIN_LIVE"], None, False, None, id="listed-deny-word"),
    pytest.param({"PATH": "/bin"}, {"PATH": "/bin"}, [], None, False, None, id="no-secrets"),
    pytest.param({"SIGNATURE_X": "hidden", "AA_TOKEN": "secret", "PATH": "/bin"},
                 {"PATH": "/bin"}, ["AA_TOKEN", "SIGNATURE_X"],
                 '[job_env]\ndrop_affixes = ["SIG"]\n', False, None, id="config-extra-affix"),
    pytest.param({"X_BEARER": "hidden", "X_BEARERS": "okay"}, {"X_BEARERS": "okay"}, ["X_BEARER"],
                 '[job_env]\ndrop_parts = ["BEARER"]\n', True, None, id="config-override-extra-part"),
    pytest.param({"BEARER_X": "hidden", "PATH": "/bin"}, {"PATH": "/bin"}, ["BEARER_X"],
                 '[job_env]\ndrop_parts = [" BEARER "]\n', False, None, id="padded-part"),
    pytest.param({"X_BEARER": "hidden", "SIGNATURE_X": "shown", "PATH": "/bin"},
                 {"SIGNATURE_X": "shown", "PATH": "/bin"}, ["X_BEARER"],
                 '[job_env]\ndrop_affixes = "SIG"\ndrop_parts = ["BEARER"]\n',
                 False, "drop_affixes", id="scalar-affix-keeps-part"),
    pytest.param({"AA_TOKEN": "secret", "SIGNATURE_X": "hidden", "X_BEARER": "shown", "PATH": "/bin"},
                 {"X_BEARER": "shown", "PATH": "/bin"}, ["AA_TOKEN", "SIGNATURE_X"],
                 '[job_env]\ndrop_affixes = ["SIG"]\ndrop_parts = "BEARER"\n',
                 False, "job_env.drop_parts", id="bad-part-keeps-affix"),
    pytest.param({"AA_TOKEN": "secret", "PATH": "/bin"}, {"PATH": "/bin"}, ["AA_TOKEN"],
                 '[job_env\n', False, "not read", id="invalid-toml"),
    pytest.param({"AA_TOKEN": "secret", "X_BEARER": "hidden", "PATH": "/bin"},
                 {"PATH": "/bin"}, ["AA_TOKEN", "X_BEARER"],
                 '[job_env]\ndrop_parts = ["BEARER", 1]\n', False, "1", id="invalid-pattern-list"),
    pytest.param({"AA_TOKEN": "secret", "SIGNATURE_X": "hidden", "PATH": "/bin"},
                 {"PATH": "/bin"}, ["AA_TOKEN", "SIGNATURE_X"],
                 '[job_env]\ndrop_affixes = ["", "SIG"]\n', False, "''", id="empty-affix"),
    pytest.param({"AA_TOKEN": "secret", "X_BEARER": "hidden", "PATH": "/bin"},
                 {"PATH": "/bin"}, ["AA_TOKEN", "X_BEARER"],
                 '[job_env]\ndrop_parts = ["  ", "BEARER"]\n', False, "'  '", id="blank-part"),
    pytest.param({"SIGNATURE_X": "hidden", "PATH": "/bin"}, {"PATH": "/bin"}, ["SIGNATURE_X"],
                 '[job_env]\ndrop_affixes = [" SIG "]\n', False, None, id="padded-affix"),
    pytest.param({"AA_TOKEN": "secret", "PATH": "/bin"}, {"PATH": "/bin"}, ["AA_TOKEN"],
                 None, "missing", "not read", id="missing-override"),
    pytest.param({"X_BEARER": "hidden"}, {}, ["X_BEARER"],
                 '[job_env]\ndrop_parts = ["BEARER"]\n', "relative", None, id="relative-override"),
    pytest.param({"AA_TOKEN": "secret", "PATH": "/bin"}, {"PATH": "/bin"}, ["AA_TOKEN"],
                 None, "empty", None, id="empty-override"),
    pytest.param({"X_BEARER": "hidden"}, {}, ["X_BEARER"],
                 '[job_env]\ndrop_parts = ["BEARER"]\n', "home", None, id="home-override"),
])
def test_store_job_keeps_no_secret_names(ports, tmp_path, capsys, monkeypatch, env, expected, dropped, config, override, warning):
    ports = replace(ports, files=LocalFiles())
    q = tmp_path / "queue"
    q.mkdir()
    path = tmp_path / ("custom.toml" if override and override != "empty" else "queue.toml")
    if override == "home":
        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        ports = replace(ports, expand=lambda v: Path(v).expanduser())
        path = home / "custom.toml"
    if config is not None:
        path.write_text(config)
    if override:
        ports.env[env_name("CODETEAM_QUEUE_CONF")] = {"relative": path.name, "empty": "", "home": "~/custom.toml"}.get(override, str(path))
        ports = replace(ports, cwd=tmp_path)
    value = job("T", env=env.copy())
    original = copy.deepcopy(value)
    store_job(ports, q, "T", value)
    raw = (q / "T.json").read_bytes()
    saved = json.loads(raw)
    assert value == original
    assert saved["env"] == expected
    assert saved.get("env_dropped", []) == dropped
    assert ("env_dropped" in saved) == bool(dropped)
    for name in dropped:
        assert env[name].encode() not in raw
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == int(warning is not None)
    if warning is not None:
        assert str(path) in lines[0] and warning in lines[0]


@pytest.mark.parametrize("change, expected_env, dropped", [
    pytest.param({"state": "running"}, {"PATH": "/bin"}, ["AA_TOKEN"], id="preserve"),
    pytest.param({"env": {"PATH": "/bin", "ZZ_PASSWORD": "new-secret"}},
                 {"PATH": "/bin"}, ["AA_TOKEN", "ZZ_PASSWORD"], id="union"),
])
def test_queue_update_preserves_env_dropped(ports, tmp_path, change, expected_env, dropped):
    ports = replace(ports, files=LocalFiles())
    q = tmp_path / "queue"
    q.mkdir()
    (q / "T.json").write_text(json.dumps(job("T", env={"PATH": "/bin"}, env_dropped=["AA_TOKEN"])))
    Queue(ports, q).update("T", change)
    raw = (q / "T.json").read_bytes()
    saved = json.loads(raw)
    assert saved["env"] == expected_env
    assert saved["env_dropped"] == dropped
    assert b"new-secret" not in raw


@pytest.mark.parametrize("runner_env, expected_value, missing, stale", [
    pytest.param({"AA_TOKEN": "runner-secret"}, "runner-secret", [], None, id="present"),
    pytest.param({}, None, ["AA_TOKEN", "ZZ_PASSWORD"], None, id="missing"),
    pytest.param({"AA_TOKEN": "runner-secret"}, "runner-secret", [], ["OLD_TOKEN"], id="clears-stale"),
])
def test_runner_start_refills_dropped_env(ports, tmp_path, runner_env, expected_value, missing, stale):
    ports = replace(ports, env=runner_env)
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    names = ["AA_TOKEN"] if expected_value is not None else ["AA_TOKEN", "ZZ_PASSWORD"]
    ticket = "jq-ticket-zv"
    value = job(ticket, env={"PATH": "/bin"}, env_dropped=names, tool="zone-tool")
    if stale is not None:
        value["env_missing"] = stale
    ports.files.write_atomic(q / f"{ticket}.json", json.dumps(value))
    ports.proc.programs["zone-tool"] = lambda call: (0, Result(0))
    runner = Runner(ports, q, tmp_path / "queue.toml")
    runner.jobs = {ticket: value}
    runner.start(value)
    raw = ports.files.read_text(q / f"{ticket}.json").encode()
    saved = json.loads(raw)
    assert saved["pid"] is not None
    child_env = ports.proc.processes[saved["pid"]].invocation.env
    assert child_env.get("AA_TOKEN") == expected_value
    assert "ZZ_PASSWORD" not in child_env
    assert saved["env_missing"] == missing
    assert b"runner-secret" not in raw
    if missing:
        lines = ports.files.read_text(tmp_path / "buildq-runner.log").splitlines()
        assert len(lines) == 1
        assert lines[0].split(" ", 1)[1] == f"pid={ports.pid} start {ticket} missing environment: AA_TOKEN, ZZ_PASSWORD"


def test_requeue_clears_missing_env(world, runner, ports):
    manifest = world.q.parent / "job.toml"
    ports.files.write_text(manifest, '[land]\njin = 2\nroot_files = ["jin.toml"]\n')
    value = world.put("T", state="running", pid=999999, started=1, env_missing=["OLD_TOKEN"],
                      env={env_name("CODETEAM_MANIFEST"): str(manifest)})
    runner.children["T"] = child(ports.proc, 4)
    runner.reconcile_run(value, {})
    saved = world.read("T")
    assert saved["state"] == "queued"
    assert saved["env_missing"] == []


@pytest.mark.parametrize("case, missing, state, reason, exit_code", [
    pytest.param("gone", ["ZZ_PASSWORD", "AA_TOKEN"], "broken",
                 "process gone without a fresh record; missing env: AA_TOKEN, ZZ_PASSWORD", "unknown", id="gone-missing"),
    pytest.param("gone", [], "broken", "process gone without a fresh record", "unknown", id="gone-empty"),
    pytest.param("spawn", ["AA_TOKEN"], "broken", "; missing env: AA_TOKEN", "unknown", id="spawn-missing"),
    pytest.param("FAIL", ["AA_TOKEN"], "done", "missing env: AA_TOKEN", 1, id="fail-missing"),
    pytest.param("PASS", ["AA_TOKEN"], "done", None, 0, id="pass-missing"),
])
def test_failed_settle_names_missing_env(world, runner, ports, case, missing, state, reason, exit_code):
    value = world.put("T", state="running", pid=999999, started=1, env_missing=missing)
    if case == "spawn":
        value = world.put("T", env_dropped=["AA_TOKEN"], tool="not-installed")
        runner.start(value)
    else:
        if case in ("FAIL", "PASS"):
            world.write(value["record"], {"result": case, "exit": exit_code})
            runner.children["T"] = child(ports.proc, exit_code)
        runner.reconcile_run(value | {"env_missing": []}, {})
    saved = world.read("T")
    assert (saved["state"], saved["exit"]) == (state, exit_code)
    if case == "spawn":
        assert saved["reason"].startswith("could not start:") and saved["reason"].endswith(reason)
    else:
        assert saved.get("reason") == reason
