# codechi:test zit
"""Request retirement and durable records on fake work trees."""
import json
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders.paths import zone_folder_paths
from dan.landing.shared.records import read_record, save_record
from dan.model.errors import FileError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case()
    ports.proc.programs["make"] = lambda _: (0, Result(0))
    team = RequestTeam(ports)
    ports.files.ensure_folder(team.dir / "queue")
    return team, ports


@pytest.mark.parametrize("own", [None, [], ["feature/z.py", "shared.lock", "feature/*.py"]])
def test_sparse_request_expands_dependencies_and_deduplicates_root_files(case, own):
    team, ports = case
    team.zones = {"app": ["default/app"], "dep": ["deps/lib", "deps/tools"]}
    team.m = {"lanes": [{"name": "app", "deps": ["dep"]}], "land": {"root_files": ["shared.lock", "root-*.lock"]}}
    ports.history.file_list = Mock(return_value=["default/app/x", "deps/lib/x", "deps/tools/x", "shared.lock",
                                                "feature/z.py", "feature/a.py", "root-z.lock", "root-a.lock"])
    expected = (["feature/z.py", "shared.lock", "feature/a.py", "deps/lib", "deps/tools"] if own else
                ["default/app", "deps/lib", "deps/tools", "shared.lock"])
    assert zone_folder_paths(ports, team, "app", own, at="HEAD") == expected + ["root-a.lock", "root-z.lock"]


def test_record_publishes_one_whole_durable_document(case, monkeypatch):
    team, ports = case
    path = team.wo_file("w")
    write = Mock(wraps=ports.files.write_atomic)
    monkeypatch.setattr(ports.files, "write_atomic", write)
    save_record(ports, path, {"n": 2})
    write.assert_called_once_with(path, '{\n "n": 2\n}\n', durable=True)
    assert team.wo("w") == {"n": 2}


@pytest.mark.parametrize("fails", [False, True])
def test_retirement_saves_before_removing_live_record(case, monkeypatch, fails):
    from dan.landing.folders import retirement

    team, ports = case
    rec = dict(wo="ticket", zone="app", tree="/missing", workspace="ws")
    team.save_wo(rec)
    live = team.wo_file("ticket")
    old = ports.files.read_text(live)
    retired = live.with_suffix(".retired.json")
    expected = dict(rec, retired="fixed-time")
    monkeypatch.setattr(retirement, "now", lambda _: "fixed-time")
    if fails:
        monkeypatch.setattr(ports.files, "write_atomic", Mock(side_effect=OSError("disk full")))

    if fails:
        with pytest.raises(OSError, match="disk full"):
            retirement.retire_request(ports, team, rec, "zit")
        assert ports.files.read_text(live) == old
        assert not ports.files.exists(retired)
    else:
        retirement.retire_request(ports, team, rec, "zit")
        expected["removed_by"] = "zit"
        assert ports.files.read_text(retired) == json.dumps(expected, indent=1) + "\n"
        assert not ports.files.exists(live)


def test_two_writers_publish_complete_records_in_completion_order(case, monkeypatch):
    team, ports = case
    path = team.wo_file("shared")
    old = {"wo": "shared", "writer": "initial"}
    team.save_wo(old)
    pending = []
    publish = ports.files.write_atomic

    def stage(target, text, *, durable):
        assert durable and target == path
        pending.append((target, text))

    monkeypatch.setattr(ports.files, "write_atomic", stage)
    for writer in ("A", "B"):
        save_record(ports, path, dict(old, writer=writer, payload=[writer] * 500))
        assert team.wo("shared") == old
    for writer, (target, text) in zip(("B", "A"), reversed(pending), strict=True):
        publish(target, text, durable=True)
        assert team.wo("shared") == dict(old, writer=writer, payload=[writer] * 500)
        assert list(ports.files.glob(path.parent, "*.json")) == [path]


def test_missing_record_default_does_not_hide_damage(landing_case):
    ports, team = landing_case
    path = team.wo_file("gone")
    assert read_record(ports.files, path, {}) == {}
    team.save_record(path, {"members": []})
    assert read_record(ports.files, path, {}) == {"members": []}
    ports.files.write_text(path, "{")
    with pytest.raises(json.JSONDecodeError):
        read_record(ports.files, path, {})
    with pytest.raises(FileError):
        read_record(ports.files, team.dir, {})
