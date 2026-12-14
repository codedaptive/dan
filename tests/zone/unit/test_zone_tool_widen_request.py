import pytest
from dan.zone.cmd_check import cmd_check
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.constants import REFUSED


@pytest.fixture
def calls(zone_ports, patch_zt, tmp_path):
    zone_ports.env = {"CODETEAM_MANIFEST": "/virtual/team.toml"}
    events = []
    patch_zt("widen_request", lambda root, env: events.append(("widen", root, env)))
    patch_zt("snapshot", lambda root: events.append(("snapshot", root)) or "snapshot")
    patch_zt("code_hash", lambda root, scope, snap: events.append(("hash", root)) or "hash")
    return events


def test_check_widens_before_snapshot_and_hash(zone_ports, calls, patch_zt, tmp_path):
    patch_zt("_guards_load_strict", lambda root: {})
    patch_zt("guards_write_back", lambda root, guards: None)
    patch_zt("run_check", lambda *args, **kwargs: (True, [], "test"))
    assert cmd_check(["zone"], ports=zone_ports) == 0
    assert calls == [("widen", tmp_path, zone_ports.env), ("snapshot", tmp_path), ("hash", tmp_path)]
    assert calls[0][2] is zone_ports.env


@pytest.mark.parametrize("cached", [False, True], ids=["snapshot", "record-hit"])
def test_job_submit_widens_before_snapshot_or_record_hit(zone_ports, calls, patch_zt, tmp_path, cached):
    patch_zt("guard_run", lambda *args: "refused")

    def record_hit(root, *args):
        calls.append(("record_hit", root))
        return None, None, "hash", None, None

    patch_zt("record_hit", record_hit)
    args = (["--cached"] if cached else []) + ["--", "test-command"]
    assert cmd_job_submit(args, ports=zone_ports) == REFUSED
    expected = [("widen", tmp_path, zone_ports.env)]
    expected += [("record_hit", tmp_path)] if cached else [("snapshot", tmp_path), ("hash", tmp_path)]
    assert calls == expected
    assert calls[0][2] is zone_ports.env


def test_running_job_goes_directly_to_cmd_test_without_widening(zone_ports, calls, patch_zt):
    zone_ports.env["CODETEAM_BUILDQ_TICKET"] = "ticket"
    forwarded = []
    patch_zt("cmd_test", lambda args: forwarded.append(args) or 17)
    assert cmd_job_submit(["--", "test-command"], ports=zone_ports) == 17
    assert forwarded == [["--", "test-command"]]
    assert calls == []


@pytest.mark.parametrize("scope", [
    pytest.param("pkg", id="folder-with-no-own-checks-at-level"),
    pytest.param("pkg/test_one.py", id="existing-file"),
    pytest.param("pkg/tests", id="existing-non-zone-folder"),
])
def test_ccjin_all_proven_empty_folder_or_file(zone_ports, scope, tmp_path, monkeypatch):
    import importlib

    module = importlib.import_module("dan.zone.ccjin_all_proven")
    manifest = tmp_path / "team.toml"
    zone_ports.files.write_atomic(manifest, '[[lanes]]\nname = "pkg"\npath = "pkg"\n')
    zone_ports.files.ensure_folder(tmp_path / "pkg" / "tests")
    zone_ports.files.write_atomic(tmp_path / "pkg" / "test_one.py", "")
    zone_ports.files.write_atomic(tmp_path / "pkg" / "jin.toml", '[[check]]\nid = "pkg-zone"\nlevel = "zone"\n')
    zone_ports.env["CODETEAM_MANIFEST"] = str(manifest)
    zone_ports.env["CODETEAM_TEST_GROUP"] = "unit"
    calls = []

    def call(root, words, **kwargs):
        calls.append((root, words))
        return {"exit": 0}

    monkeypatch.setattr(module, "ccjin_json", call)
    assert module.ccjin_all_proven(tmp_path, scope, ports=zone_ports) is False
    assert calls == []
