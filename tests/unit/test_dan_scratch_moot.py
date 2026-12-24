# codechi:test zut
import os
import shutil
import subprocess
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.adapters.moot.call_body import call_body
from dan.contracts.validation.bound_net import BoundNet
from dan.contracts.validation.child_effects_proof import child_effects_proof
from dan.contracts.validation.child_env_proof import child_env_proof
from dan.contracts.validation.estate_id_proof import estate_id_proof
from dan.contracts.validation.estate_record_proof import estate_record_proof
from dan.contracts.validation.open_paths_proof import open_paths_proof
from dan.contracts.validation.planned_estate import planned_estate
from dan.contracts.validation.read_catalog import read_catalog
from dan.contracts.validation.scratch_catalog import scratch_catalog
from dan.contracts.validation.scratch_env import scratch_env
from dan.contracts.validation.scratch_moot import scratch_moot
from dan.contracts.validation.scratch_moot_record import ScratchMoot
from dan.contracts.validation.scratch_observer import scratch_observer
from dan.contracts.validation.serve_log_proof import serve_log_proof
from dan.contracts.validation.stores_proof import stores_proof
from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet


@pytest.mark.parametrize("case", [
    "valid-spaced-paths", "command-failed", "missing-header", "location-outside-root",
    "estate-outside-root", "malformed-entry",
])
def test_read_catalog(tmp_path, case):
    root = tmp_path.resolve() / "scratch"
    location = root / "Application Support" / "com.mootx01.ce" / "databases"
    other = root.parent / "outside-catalog"
    header_location = other if case == "location-outside-root" else location
    estate_path = other / "default" if case == "estate-outside-root" else location / "default"
    output = (f"Estates (default location {header_location}):\n"
              f"  default (active)  {estate_path}\n"
              f"  dan-contract  {location / 'dan-contract'}\n")
    if case == "missing-header":
        output = "no catalog available\n"
    if case == "malformed-entry":
        output += "  malformed estate entry\n"
    context = nullcontext() if case == "valid-spaced-paths" else pytest.raises(pytest.fail.Exception)
    with context:
        result = read_catalog(root, 1 if case == "command-failed" else 0, output, "")
        assert result == (location, {"default": location / "default", "dan-contract": location / "dan-contract"})


@pytest.mark.parametrize("case", ["valid", "already-listed", "estate-outside-root"])
def test_planned_estate(tmp_path, case):
    root = tmp_path.resolve() / "scratch"
    location = root.parent / "outside-catalog" if case == "estate-outside-root" else root / "databases"
    estates = {"dan-contract": location / "dan-contract"} if case == "already-listed" else {}
    context = nullcontext() if case == "valid" else pytest.raises(pytest.fail.Exception)
    with context:
        assert planned_estate(root, location, estates, "dan-contract") == root / "databases" / "dan-contract"


@pytest.mark.parametrize("case", ["valid", "observer-underivable", "observer-outside-root"])
def test_scratch_observer(tmp_path, case):
    root = tmp_path.resolve() / "scratch"
    base = root.parent / "outside-observer" if case == "observer-outside-root" else root
    location = base / "Application Support" / "com.mootx01.ce" / "databases"
    if case == "observer-underivable":
        location = root / "databases"
    context = nullcontext() if case == "valid" else pytest.raises(pytest.fail.Exception)
    with context:
        assert scratch_observer(root, location) == root / "Application Support" / "com.mootx01.ce" / "moot-mgr" / "stats.sqlite"


@pytest.mark.parametrize("case", [
    "valid", "port-4242", "start-line-wrong-path", "missing-in-memory",
    "missing-identity-in-memory", "ready-line-wrong-port",
])
def test_serve_log_proof(tmp_path, case):
    estate = tmp_path.resolve() / "dan-contract"
    port = 4242 if case == "port-4242" else 54321
    start_estate = estate.parent / "other" if case == "start-line-wrong-path" else estate
    ready_port = 54322 if case == "ready-line-wrong-port" else port
    memory_line = ("mootx01 serve: IN-MEMORY backend (--in-memory) — estate exists only for this process; "
                   "accuracy-measurement posture (transient: identity in memory, no federation, no charters, "
                   "no Keychain writes).")
    if case == "missing-in-memory":
        memory_line = "persistent backend; identity in memory"
    if case == "missing-identity-in-memory":
        memory_line = memory_line.replace("identity in memory", "identity on disk")
    lines = [f"mootx01 serve starting (estate: dan-contract [registered] at {start_estate}, transport: HTTP :{port})",
             memory_line, f"mootx01 serve ready (81 tools, resident HTTP on 127.0.0.1:{ready_port})"]
    context = nullcontext() if case == "valid" else pytest.raises(pytest.fail.Exception)
    with context:
        assert serve_log_proof(estate, port, lines) is None


@pytest.mark.parametrize(("record", "valid"), [
    pytest.param({"name": "dan-contract"}, True, id="valid"),
    pytest.param([], False, id="non-dict"),
    pytest.param({"id": "x"}, False, id="id"),
    pytest.param({"estate_id": "x"}, False, id="estate-id"),
    pytest.param({"estateId": "x"}, False, id="estate-id-camel"),
])
def test_estate_record_proof(record, valid):
    with nullcontext() if valid else pytest.raises(pytest.fail.Exception):
        assert estate_record_proof(record) is None


@pytest.mark.parametrize(("first", "second", "valid"), [
    pytest.param("12345678-1234-4234-8234-123456789abc", "12345678-1234-4234-8234-123456789abc", True, id="valid"),
    pytest.param("not-a-uuid", "not-a-uuid", False, id="non-uuid"),
    pytest.param("12345678-1234-4234-8234-123456789abc", "not-a-uuid", False, id="second-non-uuid"),
    pytest.param("12345678-1234-4234-8234-123456789abc", "12345678-1234-4234-8234-123456789abd", False, id="estate-id-mismatch"),
])
def test_estate_id_proof(first, second, valid):
    with nullcontext() if valid else pytest.raises(pytest.fail.Exception):
        assert estate_id_proof(first, second) == "12345678-1234-4234-8234-123456789abc"


@pytest.mark.parametrize(("case", "opens", "valid"), [
    pytest.param("binary-txt-passes", [("txt", "", "live/.mootx01/bin/mootx01")], True, id="binary-txt-passes"),
    pytest.param("binary-read-passes", [("3", "r", "live/.mootx01/bin/mootx01")], True, id="binary-read-passes"),
    pytest.param("model-read-passes", [("4", "r", "live/.mootx01/bin/mootx01_X.bundle/model.aimodelx/main-this.odix")], True, id="model-read-passes"),
    pytest.param("scratch-write-passes", [("5", "u", "scratch/x.sqlite")], True, id="scratch-write-passes"),
    pytest.param("binary-write-fails", [("6", "w", "live/.mootx01/bin/mootx01")], False, id="binary-write-fails"),
    pytest.param("model-update-fails", [("7", "u", "live/.mootx01/bin/mootx01_X.bundle/model.aimodelx/main-this.odix")], False, id="model-update-fails"),
    pytest.param("catalog-fails", [("8", "r", "live/Library/Application Support/com.mootx01.ce/estatecatalog.json")], False, id="catalog-fails"),
    pytest.param("stats-fails", [("9", "u", "live/Library/Application Support/com.mootx01.ce/moot-mgr/stats.sqlite")], False, id="stats-fails"),
    pytest.param("estate-fails", [("10", "r", "live/Library/Application Support/com.mootx01.ce/databases/default/estate.sqlite")], False, id="estate-fails"),
    pytest.param("config-fails", [("11", "r", "live/.mootx01/config.json")], False, id="config-fails"),
    pytest.param("empty-fails", [], False, id="empty-fails"),
    pytest.param("all-failures-listed", [
        ("8", "r", "live/Library/Application Support/com.mootx01.ce/estatecatalog.json"),
        ("9", "u", "live/Library/Application Support/com.mootx01.ce/moot-mgr/stats.sqlite"),
    ], False, id="all-failures-listed"),
])
def test_open_paths_proof(tmp_path, case, opens, valid):
    root = tmp_path.resolve()
    binary = root / "live/.mootx01/bin/mootx01"
    bundle = root / "live/.mootx01/bin/mootx01_X.bundle"
    entries = [(fd, access, str(root / path)) for fd, access, path in opens]
    if valid:
        assert open_paths_proof(entries, (root / "scratch",), (binary, bundle)) is None
    else:
        with pytest.raises(pytest.fail.Exception) as excinfo:
            open_paths_proof(entries, (root / "scratch",), (binary, bundle))
        if case == "all-failures-listed":
            assert str(root / "live/Library/Application Support/com.mootx01.ce/estatecatalog.json") in str(excinfo.value)
            assert str(root / "live/Library/Application Support/com.mootx01.ce/moot-mgr/stats.sqlite") in str(excinfo.value)


@pytest.mark.parametrize(("case", "required", "valid"), [
    pytest.param("valid-observer", True, True, id="valid-observer"),
    pytest.param("wrong-store", False, False, id="wrong-store"),
    pytest.param("no-store-line-required", True, False, id="no-store-line-required"),
    pytest.param("no-store-line-early", False, True, id="no-store-line-early"),
])
def test_stores_proof(tmp_path, case, required, valid):
    observer = tmp_path.resolve() / "Application Support" / "moot-mgr" / "stats.sqlite"
    store = observer.parent / "other.sqlite" if case == "wrong-store" else observer
    lines = ["observer starting"] if case.startswith("no-store-line") else [f"observer store: {store}, enabled"]
    with nullcontext() if valid else pytest.raises(pytest.fail.Exception):
        assert stores_proof(observer, lines, required=required) is None


@pytest.mark.parametrize(("key", "change", "valid"), [
    pytest.param("", "", True, id="scratch-env"),
    *[pytest.param(key, change, False, id=f"{key}-{change}")
      for key in ("CFFIXED_USER_HOME", "HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                  "XDG_STATE_HOME", "XDG_CACHE_HOME", "TMPDIR") for change in ("missing", "outside")],
    pytest.param("MOOT_CONFIG", "extra", False, id="moot-key"), pytest.param("OTHER_ESTATE_PATH", "extra", False, id="estate-key"),
    pytest.param("XDG_DATA_DIRS", "extra", False, id="xdg-data-dirs-key"), pytest.param("XDG_RUNTIME_DIR", "extra", False, id="xdg-runtime-dir-key"),
])
def test_child_env_proof(tmp_path, monkeypatch, key, change, valid):
    monkeypatch.setattr(os, "environ", {})
    root = tmp_path / "scratch"
    env = scratch_env(root)
    if change == "missing":
        del env[key]
    elif change:
        env[key] = str(tmp_path / "outside" if change == "outside" else root)
    with nullcontext() if valid else pytest.raises(pytest.fail.Exception):
        assert child_env_proof(root, env) is None


@pytest.mark.parametrize(("before", "after", "valid"), [
    pytest.param([], ["db/estate", "catalog.json"], True, id="estate-and-other-path-new"),
    pytest.param([], ["catalog.json"], False, id="estate-missing"),
    pytest.param([], ["db/estate", "db/estate/data"], False, id="nothing-new-outside-estate"),
    pytest.param(["db/estate"], ["db/estate", "catalog.json"], False, id="estate-not-new"),
    pytest.param(["catalog.json"], ["db/estate", "catalog.json"], False, id="catalog-not-new"),
])
def test_child_effects_proof(tmp_path, before, after, valid):
    root = tmp_path / "scratch"
    with nullcontext() if valid else pytest.raises(pytest.fail.Exception):
        assert child_effects_proof(root, root / "db/estate", frozenset(root / p for p in before),
                                   frozenset(root / p for p in after)) is None


def test_scratch_env(tmp_path, monkeypatch):
    monkeypatch.setattr(os, "environ", {"MOOT_X": "m", "OTHER_ESTATE": "e", "XDG_DATA_DIRS": "d", "PATH": "/bin"})
    root = tmp_path / "scratch"
    assert scratch_env(root) == {
        "PATH": "/bin", "HOME": str(root / "home"), "CFFIXED_USER_HOME": str(root / "home"), "TMPDIR": str(root / "home"),
        "XDG_CONFIG_HOME": str(root / "home"), "XDG_DATA_HOME": str(root / "home"),
        "XDG_STATE_HOME": str(root / "home"), "XDG_CACHE_HOME": str(root / "home"),
    }


@pytest.mark.parametrize(("case", "tool", "arguments"), [
    pytest.param("valid-bound-estate", "moot_memory_list", {"estate_id": "scratch-id"}, id="valid-bound-estate"),
    pytest.param("valid-status-without-estate", "moot_estate_status", {}, id="valid-status-without-estate"),
    pytest.param("wrong-url", "moot_memory_list", {"estate_id": "scratch-id"}, id="wrong-url"),
    pytest.param("estate-id-mismatch", "moot_memory_list", {"estate_id": "other-id"}, id="estate-id-mismatch"),
    pytest.param("missing-estate-id", "moot_memory_list", {}, id="missing-estate-id"),
    pytest.param("status-wrong-estate-id", "moot_estate_status", {"estate_id": "other-id"}, id="status-wrong-estate-id"),
])
def test_bound_net_post(case, tool, arguments):
    url = "http://127.0.0.1:54321"
    net = FakeNet(FakeClock())
    net.route("POST", url, b"ok")
    bound = BoundNet(ScratchMoot(url, "scratch-id"), net)
    body = call_body(tool, arguments)
    target = "http://127.0.0.1:54322" if case == "wrong-url" else url
    if case.startswith("valid-"):
        assert bound.post(target, body, timeout=1, headers={"X-Test": "yes"}) == b"ok"
        assert net.requests == [("POST", url, body, {"X-Test": "yes"}, 1)]
    else:
        with pytest.raises(pytest.fail.Exception):
            bound.post(target, body, timeout=1)
        assert net.requests == []


@pytest.mark.parametrize("case", [
    "catalog-outside-root", "observer-underivable", "list-output-outside",
    "create-output-outside", "create-no-estate", "root-missing", "home-unwritable",
])
def test_scratch_moot_no_server(tmp_path, monkeypatch, case):
    root = tmp_path.resolve() / "scratch"
    if case != "root-missing":
        root.mkdir()
    if case == "home-unwritable":
        (root / "home").touch()
    location = root / "Library/Application Support/com.mootx01.ce/databases"
    if case == "catalog-outside-root":
        location = root.parent / "outside-catalog"
    elif case == "observer-underivable":
        location = root / "databases"
    created, cwds = [], []

    def run(args, **kwargs):
        cwds.append(Path(kwargs["cwd"]))
        if args == ["mootx01", "db", "create", "dan-contract", "--no-encrypt"]:
            created.append(True)
            if case != "create-no-estate":
                (location / "dan-contract").mkdir(parents=True)
            (root / "estatecatalog.json").touch()
            output = f"created at {root.parent / 'outside'}" if case == "create-output-outside" else ""
            return subprocess.CompletedProcess(args, 0, output, "")
        assert args == ["mootx01", "db", "list"]
        output = f"Estates (default location {location}):\n  default (active)  {location / 'default'}\n"
        if created:
            output += f"  dan-contract  {location / 'dan-contract'}\n"
        stderr = f"catalog at {root.parent / 'outside'}" if case == "list-output-outside" else ""
        return subprocess.CompletedProcess(args, 0, output, stderr)

    popen = Mock()
    monkeypatch.setattr(shutil, "which", lambda name: str(root / "mootx01"))
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "Popen", popen)
    with pytest.raises(pytest.fail.Exception) as excinfo:
        with scratch_moot(root):
            raise AssertionError("server must not start")
    popen.assert_not_called()
    errors = {"root-missing": "missing or not a folder", "home-unwritable": "Cannot create scratch moot home"}
    if case in errors:
        assert errors[case] in str(excinfo.value)
        assert str(root) in str(excinfo.value)
        assert cwds == []
    else:
        assert cwds and all(cwd == root / "home" for cwd in cwds)
    assert bool(created) is (case in {"observer-underivable", "create-output-outside", "create-no-estate"})


def test_scratch_catalog_rejects_child_env(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    env = scratch_env(root)
    env["MOOT_CONFIG"] = str(root / "config")
    run = Mock()
    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(pytest.fail.Exception):
        scratch_catalog(root, env)
    run.assert_not_called()
