from types import SimpleNamespace

import pytest

from zone_tool.cmd_job_submit import REFUSED


@pytest.fixture
def zt(zt, monkeypatch, tmp_path):
    monkeypatch.setattr(zt.os, "environ", {"CODETEAM_MANIFEST": "/virtual/team.toml"})
    return zt


@pytest.fixture
def calls(zt, patch_zt, monkeypatch, tmp_path):
    events = []
    patch_zt("top", lambda: tmp_path)
    patch_zt("jj_widen_request", lambda root, env: events.append(("widen", root, env)))
    patch_zt("snapshot", lambda root: events.append(("snapshot", root)) or "snapshot")
    patch_zt("code_hash", lambda root, scope, snap: events.append(("hash", root)) or "hash")
    return events


def test_check_widens_before_snapshot_and_hash(zt, calls, patch_zt, tmp_path):
    patch_zt("_guards_load_strict", lambda root: {})
    patch_zt("guards_write_back", lambda root, guards: None)
    patch_zt("run_check", lambda *args, **kwargs: (True, [], "test"))
    assert zt.cmd_check(["zone"]) == 0
    assert calls == [("widen", tmp_path, zt.os.environ), ("snapshot", tmp_path), ("hash", tmp_path)]
    assert calls[0][2] is zt.os.environ


@pytest.mark.parametrize("cached", [False, True], ids=["snapshot", "record-hit"])
def test_job_submit_widens_before_snapshot_or_record_hit(zt, calls, patch_zt, tmp_path, cached):
    patch_zt("queue_dir", lambda: SimpleNamespace(exists=lambda: False))
    patch_zt("guard_run", lambda *args: "refused")

    def record_hit(root, *args):
        calls.append(("record_hit", root))
        return None, None, "hash", None, None

    patch_zt("record_hit", record_hit)
    args = (["--cached"] if cached else []) + ["--", "test-command"]
    assert zt.cmd_job_submit(args) == REFUSED
    expected = [("widen", tmp_path, zt.os.environ)]
    expected += [("record_hit", tmp_path)] if cached else [("snapshot", tmp_path), ("hash", tmp_path)]
    assert calls == expected
    assert calls[0][2] is zt.os.environ


def test_running_job_goes_directly_to_cmd_test_without_widening(zt, calls, patch_zt):
    zt.os.environ["CODETEAM_BUILDQ_TICKET"] = "ticket"
    forwarded = []
    patch_zt("cmd_test", lambda args: forwarded.append(args) or 17)
    assert zt.cmd_job_submit(["--", "test-command"]) == 17
    assert forwarded == [["--", "test-command"]]
    assert calls == []


@pytest.mark.parametrize("scope", [
    pytest.param("pkg", id="folder-with-no-own-checks-at-level"),
    pytest.param("pkg/test_one.py", id="existing-file"),
    pytest.param("pkg/tests", id="existing-non-zone-folder"),
])
def test_ccjin_all_proven_empty_folder_or_file(scope, tmp_path, monkeypatch):
    import importlib

    module = importlib.import_module("zone_tool.ccjin_all_proven")
    manifest = tmp_path / "team.toml"
    manifest.write_text('[[lanes]]\nname = "pkg"\npath = "pkg"\n', encoding="utf-8")
    (tmp_path / "pkg" / "tests").mkdir(parents=True)
    (tmp_path / "pkg" / "test_one.py").touch()
    (tmp_path / "pkg" / "jin.toml").write_text(
        '[[check]]\nid = "pkg-zone"\nlevel = "zone"\n', encoding="utf-8"
    )
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("CODETEAM_TEST_GROUP", "unit")
    calls = []

    def call(root, words):
        calls.append((root, words))
        return {"exit": 0}

    monkeypatch.setattr(module, "ccjin_json", call)
    assert module.ccjin_all_proven(tmp_path, scope) is False
    assert calls == []
