# codechi:test zit
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.approval.fold import cmd_fold
from dan.landing.folders.cleanup import finish_joined_folder
from dan.landing.folders.remove import cmd_folder_remove
from dan.model.process import Result
from dan.testing.landing_folders import disposal_case, folder_case


@pytest.mark.parametrize("case,clean,ok,calls", [
    ("pass", {"ran": True, "exit": 0, "bytes": 3, "command": ["make", "clean"]}, True,
     [("make", "-n", "clean"), ("make", "clean")]),
    ("clean-fails", {"ran": True, "exit": 2, "bytes": 3, "command": ["make", "clean"]}, False,
     [("make", "-n", "clean"), ("make", "clean")]),
    ("clean-absent", {"ran": False, "exit": None, "bytes": 0, "absent": True, "command": ["make", "clean"]}, False,
     [("make", "-n", "clean")]),
    ("no-make", {"ran": False, "exit": None, "bytes": 0, "error": "cannot start ['make', '-n', 'clean']",
                 "command": ["make", "clean"]}, False, [("make", "-n", "clean")]),
    ("zone-clean", {"ran": True, "exit": 0, "bytes": 3,
                    "command": ["make", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean"]},
     True, [("make", "-n", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean"),
            ("make", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean")]),
    ("missing-zone-mk", {"ran": False, "exit": None, "bytes": 0, "absent": True,
                         "command": ["make", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean"]},
     False, []),
], ids=["pass", "clean-fails", "clean-absent", "no-make", "zone-clean", "missing-zone-mk"])
@pytest.mark.parametrize("record", ["live", "retired"])
def test_completion_clean(case, clean, ok, calls, record, capsys):
    from dan.landing.folders.completion_clean import completion_clean

    ports = folder_case()
    team = RequestTeam(ports)
    tree = team.root / "wo/app/work"
    ports.files.ensure_folder(tree)
    ports.here = Path("/tool/bin")
    if case not in ("zone-clean", "missing-zone-mk"):
        ports.files.write_text(tree / "Makefile", "clean:\n")
    if case == "zone-clean":
        ports.files.ensure_folder("/tool/zone")
        ports.files.write_text("/tool/zone/zone.mk", "zone-clean:\n")
    rec = {"wo": "work", "tree": str(tree)}
    live = team.wo_file("work")
    path = live if record == "live" else live.with_suffix(".retired.json")
    team.save_record(path, rec)
    ports.proc.run = Mock(wraps=ports.proc.run)
    if case == "no-make":
        ports.proc.programs.pop("make", None)
    else:
        def make(inv):
            probe = "-n" in inv.argv
            return 0, Result(2 if (probe and case == "clean-absent") or
                             (not probe and case == "clean-fails") else 0,
                             b"" if probe else b"ab", b"" if probe else b"c")
        ports.proc.programs["make"] = make
    assert completion_clean(ports, team, rec, tree) is ok
    assert rec["make_clean"] == clean
    saved = json.loads(ports.files.read_text(path))
    assert saved["make_clean"] == clean
    assert [(tuple(c.args[0]), c.kwargs["cwd"]) for c in ports.proc.run.call_args_list] == [
        (call, str(tree)) for call in calls
    ]
    lines = capsys.readouterr().err.splitlines()
    if case == "no-make":
        assert len(lines) == 1
        assert lines[0].startswith("kept work: make clean could not run: ")
    else:
        expected = {"pass": [], "zone-clean": [], "clean-fails": ["kept work: make clean exited 2"],
                    "clean-absent": ["kept work: make clean absent"],
                    "missing-zone-mk": ["kept work: make clean absent"]}
        assert lines == expected[case]


@pytest.fixture(name="disposal_case")
def disposal_fixture():
    ports, team, tree, events = disposal_case()
    ports.files.write_text(tree / "Makefile", "clean:\n")
    return ports, team, tree, events


@pytest.mark.parametrize("drop,rc,clean", [
    (False, 0, {"ran": True, "exit": 0, "bytes": 0, "command": ["make", "clean"]}),
    (False, 2, {"ran": True, "exit": 2, "bytes": 0, "command": ["make", "clean"]}),
    (True, 0, {"ran": True, "exit": 0, "bytes": 0, "command": ["make", "clean"]}),
    (True, 2, {"ran": True, "exit": 2, "bytes": 0, "command": ["make", "clean"]}),
], ids=["pass", "clean-fails", "drop-pass", "drop-clean-fails"])
def test_folder_remove(disposal_case, drop, rc, clean, capsys):
    ports, team, tree, events = disposal_case
    team.save_wo({"wo": "work", "zone": "app", "tree": str(tree), "workspace": "work"})
    ports.proc.programs["make"] = lambda inv: (events.append((inv.argv, inv.cwd)) or 0,
                                               Result(rc if inv.argv == ("make", "clean") else 0))

    def wuji_drop(repo, folder, *, drop):
        events.append(("drop", str(folder)))
        ports.files.remove_tree(folder)

    ports.history.wuji.remove = Mock(side_effect=wuji_drop)
    exit_code = None
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="work", force=False, drop=drop, reason="give up" if drop else None))
    except SystemExit as exc:
        exit_code = exc.code
    assert (exit_code is None) == (rc == 0)
    assert events == [(('make', '-n', 'clean'), str(tree)), (('make', 'clean'), str(tree))] + (
        [("drop" if drop else "remove", str(tree))] if rc == 0 else [])
    assert ports.files.is_dir(tree) == (rc != 0)
    assert ports.history.remove_folder.called == (rc == 0 and not drop)
    if rc == 0 and drop:
        ports.history.wuji.remove.assert_called_once_with(team.repo, tree, drop=True)
    else:
        ports.history.wuji.remove.assert_not_called()
    live = team.wo_file("work")
    retired = live.with_suffix(".retired.json")
    assert ports.files.exists(live) == (rc != 0)
    assert ports.files.exists(retired) == (rc == 0)
    saved = json.loads(ports.files.read_text(live if rc else retired))
    assert saved["make_clean"] == clean
    assert saved.get("drop_reason") == ("give up" if drop and rc == 0 else None)
    if rc:
        lines = capsys.readouterr().err.splitlines()
        if isinstance(exit_code, str):
            lines.append(exit_code)
        assert f"kept work: {tree} not removed" in lines


@pytest.mark.parametrize("rc,clean", [
    (0, {"ran": True, "exit": 0, "bytes": 0, "command": ["make", "clean"]}),
    (2, {"ran": True, "exit": 2, "bytes": 0, "command": ["make", "clean"]}),
], ids=["pass", "clean-fails"])
def test_finish_joined_folder(disposal_case, rc, clean, capsys):
    ports, team, tree, events = disposal_case
    ports.files.ensure_folder(tree / "cargo-target")
    rec = {"wo": "work", "zone": "app", "tree": str(tree), "workspace": "work", "joined": "now"}
    team.save_wo(rec)

    def make(inv):
        events.append((inv.argv, inv.cwd, ports.files.is_dir(tree / "cargo-target")))
        return 0, Result(rc if inv.argv == ("make", "clean") else 0)

    ports.proc.programs["make"] = make
    result = finish_joined_folder(ports, team, rec)
    assert result is (rc == 0)
    assert events == [(('make', '-n', 'clean'), str(tree), True), (('make', 'clean'), str(tree), True)] + (
        [("remove", str(tree))] if rc == 0 else [])
    assert ports.files.is_dir(tree) == (rc != 0)
    live = team.wo_file("work")
    retired = live.with_suffix(".retired.json")
    assert ports.files.exists(live) == (rc != 0)
    assert ports.files.exists(retired) == (rc == 0)
    saved = json.loads(ports.files.read_text(live if rc else retired))
    assert saved["make_clean"] == clean
    if rc:
        assert "kept work: make clean failed; folder-remove work removes it" in capsys.readouterr().err.splitlines()


@pytest.mark.parametrize("rc,clean", [
    (0, {"ran": True, "exit": 0, "bytes": 0, "command": ["make", "clean"]}),
    (2, {"ran": True, "exit": 2, "bytes": 0, "command": ["make", "clean"]}),
], ids=["pass", "clean-fails"])
def test_fold(disposal_case, rc, clean, capsys):
    ports, team, tree, events = disposal_case
    team.save_wo({"wo": "work", "zone": "app", "tree": str(tree), "workspace": "work"})
    ports.proc.programs["make"] = lambda inv: (events.append((inv.argv, inv.cwd)) or 0,
                                               Result(rc if inv.argv == ("make", "clean") else 0))
    cmd_fold(ports, team, SimpleNamespace(zone="app", fix="work"))
    assert "fold app change new" in capsys.readouterr().out
    assert events == [(('make', '-n', 'clean'), str(tree)), (('make', 'clean'), str(tree))] + (
        [("remove", str(tree))] if rc == 0 else [])
    assert ports.files.is_dir(tree) == (rc != 0)
    assert ports.history.remove_folder.called == (rc == 0)
    saved = team.wo("work")
    assert saved["make_clean"] == clean
