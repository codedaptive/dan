# codechi:test zit
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.approval.fold import cmd_fold
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.review.ended import finish_ended_folders
from dan.model.process import Result
from dan.testing.landing_folders import disposal_case, folder_case


@pytest.mark.parametrize("case,clean,ok,calls", [
    ("pass", {"ran": True, "exit": 0, "bytes": 3, "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}, True,
     [("make", "-n", "--no-print-directory", "-C", "/team/wo/app/work", "clean"), ("make", "--no-print-directory", "-C", "/team/wo/app/work", "clean")]),
    ("clean-fails", {"ran": True, "exit": 2, "bytes": 3, "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}, False,
     [("make", "-n", "--no-print-directory", "-C", "/team/wo/app/work", "clean"), ("make", "--no-print-directory", "-C", "/team/wo/app/work", "clean")]),
    ("clean-absent", {"ran": False, "exit": None, "bytes": 0, "absent": True, "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}, False,
     [("make", "-n", "--no-print-directory", "-C", "/team/wo/app/work", "clean")]),
    ("no-make", {"ran": False, "exit": None, "bytes": 0, "error": "cannot start ['make', '-n', '--no-print-directory', '-C', '/team/wo/app/work', 'clean']",
                 "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}, False, [("make", "-n", "--no-print-directory", "-C", "/team/wo/app/work", "clean")]),
    ("zone-clean", {"ran": True, "exit": 0, "bytes": 3,
                    "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean"]},
     True, [("make", "-n", "--no-print-directory", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean"),
            ("make", "--no-print-directory", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean")]),
    ("missing-zone-mk", {"ran": False, "exit": None, "bytes": 0, "absent": True,
                         "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "-f", "/tool/zone/zone.mk", "zone-clean"]},
     False, []),
    ("not-own-top", {"ran": False, "exit": None, "bytes": 0,
                     "refused": "/team/wo/app/work is not its own work tree top",
                     "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]},
     False, []),
], ids=["pass", "clean-fails", "clean-absent", "no-make", "zone-clean", "missing-zone-mk", "not-own-top"])
@pytest.mark.parametrize("record", ["live", "retired"])
def test_completion_clean(case, clean, ok, calls, record, capsys):
    from dan.landing.folders.completion_clean import completion_clean

    ports = folder_case()
    team = RequestTeam(ports)
    tree = team.root / "wo/app/work"
    ports.files.ensure_folder(tree)
    ports.here = Path("/tool/bin")
    ports.child_env = lambda **changes: {"MAKEFILES": "/other/zone/zone.mk", "CODETEAM_HOME": "/other",
                                         "KEEP": "1", **changes}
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
    ports.proc.programs["git"] = lambda _: (0, Result(0, str(team.root if case == "not-own-top" else tree).encode()))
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
    assert [(tuple(c.args[0]), c.kwargs["cwd"], c.kwargs.get("env")) for c in ports.proc.run.call_args_list
            if c.args[0][0] == "make"] == [(call, str(tree), {"KEEP": "1"}) for call in calls]
    output = capsys.readouterr()
    assert output.out == ""
    expected = {"pass": [], "zone-clean": [],
                "clean-fails": ["kept work: make clean exited 2; folder-remove work removes it"],
                "clean-absent": ["kept work: make clean absent; folder-remove work removes it"],
                "missing-zone-mk": ["kept work: make clean absent; folder-remove work removes it"],
                "no-make": ["kept work: make clean could not run: cannot start ['make', '-n', '--no-print-directory', '-C', "
                            "'/team/wo/app/work', 'clean']; folder-remove work removes it"],
                "not-own-top": ["kept work: make clean refused: /team/wo/app/work is not its own work tree top; folder-remove work removes it"]}
    assert output.err.splitlines() == expected[case]


@pytest.fixture(name="disposal_case")
def disposal_fixture():
    ports, team, tree, events = disposal_case()
    team.m["land"] = {"enabled": True}
    ports.files.write_text(tree / "Makefile", "clean:\n")
    return ports, team, tree, events


@pytest.mark.parametrize("drop,rc,clean", [
    (False, 0, {"ran": True, "exit": 0, "bytes": 0, "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}),
    (False, 2, {"ran": True, "exit": 2, "bytes": 0, "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}),
    (True, 0, {"ran": True, "exit": 0, "bytes": 0, "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}),
    (True, 2, {"ran": True, "exit": 2, "bytes": 0, "command": ["make", "--no-print-directory", "-C", "/team/wo/app/work", "clean"]}),
], ids=["pass", "clean-fails", "drop-pass", "drop-clean-fails"])
def test_folder_remove(disposal_case, drop, rc, clean, capsys):
    ports, team, tree, events = disposal_case
    team.save_wo({"wo": "work", "zone": "app", "tree": str(tree), "workspace": "work"})
    history = ports.git_history
    history.init(str(team.repo))
    tip = history.commit(str(team.repo), "base", allow_empty=True)
    history.add_worktree(str(team.repo), str(tree), tip, branch="req/app/work")
    history.init("/remote")
    history.push_ref(str(team.repo), "/remote", "refs/heads/zone/2.x/app", tip)
    team.m["land"]["zone_remote"] = "/remote"
    ports.proc.programs["make"] = lambda inv: (events.append((inv.argv, inv.cwd)) or 0,
                                               Result(rc if inv.argv == ("make", "--no-print-directory", "-C", str(tree), "clean") else 0))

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
    assert events == [(('make', '-n', '--no-print-directory', '-C', str(tree), 'clean'), str(tree)),
                      (('make', '--no-print-directory', '-C', str(tree), 'clean'), str(tree))] + (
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
        output = capsys.readouterr()
        assert output.out == ""
        assert output.err.splitlines() == ["kept work: make clean exited 2; folder-remove work removes it"]


@pytest.mark.parametrize("state", ["unique", "contained", "unset", "refused", "clean-fails"])
def test_fold(disposal_case, state, monkeypatch, capsys):
    ports, team, tree, events = disposal_case
    team.save_wo({"wo": "work", "zone": "app", "tree": str(tree), "workspace": "work"})
    history = ports.git_history
    history.init(str(team.repo))
    base = history.commit(str(team.repo), "base", allow_empty=True)
    history.add_worktree(str(team.repo), str(tree), base, branch="req/app/work")
    history.working(str(tree)).files["app/fix"] = b"fix"
    history.stage(str(tree))
    tip = history.commit(str(tree), "fix")
    remote = "/remote"
    history.init(remote)
    history.push_ref(str(team.repo), remote, "refs/heads/zone/2.x/app", tip if state == "contained" else base)
    if state != "unset":
        team.m["land"]["zone_remote"] = remote
    ports.files.ensure_folder(tree / "cargo-target")
    ports.files.write_text(tree / "cargo-target/output", "build output")
    push_ref = history.push_ref

    def observe_push(*args, **kwargs):
        events.append(("push",))
        if state == "refused":
            from dan.model.errors import GitError
            raise GitError("push refused")
        return push_ref(*args, **kwargs)

    monkeypatch.setattr(history, "push_ref", observe_push)
    readbacks = []
    remote_refs = history.remote_refs

    def observe_remote(*args, **kwargs):
        refs = remote_refs(*args, **kwargs)
        if any(ref.startswith("refs/heads/checkpoint/2.x/app/") and sha == tip for ref, sha in refs.items()):
            readbacks.append(ports.files.is_dir(tree))
            events.append(("readback",))
        return refs

    monkeypatch.setattr(history, "remote_refs", observe_remote)
    ports.proc.programs["make"] = lambda inv: (events.append((inv.argv, inv.cwd)) or 0,
        Result(2 if state == "clean-fails" and "-n" not in inv.argv else 0))
    cmd_fold(ports, team, SimpleNamespace(zone="app", fix="work"))
    output = capsys.readouterr()
    assert "fold app change new" in output.out
    kept = state in ("unset", "refused", "clean-fails")
    assert ports.files.is_dir(tree) == kept
    if kept:
        assert ports.files.read_text(tree / "cargo-target/output") == "build output"
    make_events = [(('make', '-n', '--no-print-directory', '-C', str(tree), 'clean'), str(tree)),
                   (('make', '--no-print-directory', '-C', str(tree), 'clean'), str(tree))]
    expected_events = {
        "unique": [("push",), ("readback",)] + make_events + [("remove", str(tree))],
        "contained": make_events + [("remove", str(tree))],
        "unset": [],
        "refused": [("push",)],
        "clean-fails": [("push",), ("readback",)] + make_events,
    }
    assert events == expected_events[state]
    if state in ("unique", "clean-fails"):
        assert readbacks and all(readbacks)
    checkpoints = history.remote_refs(str(team.repo), remote, ("refs/heads/checkpoint/2.x/app/*",))
    if state in ("unique", "clean-fails"):
        assert len(checkpoints) == 1
        ref, sha = next(iter(checkpoints.items()))
        assert sha == tip and ref.endswith("-" + tip[:12])
    else:
        assert not checkpoints
    if state == "refused":
        assert "push refused" in output.out + output.err
        assert len([line for line in (output.out + output.err).splitlines() if "push refused" in line]) == 1
    if state == "unset":
        assert len([line for line in (output.out + output.err).splitlines() if "zone_remote" in line]) == 1
    if state == "clean-fails":
        assert output.err.splitlines() == ["kept work: make clean exited 2; folder-remove work removes it"]


@pytest.mark.parametrize("mode", ["abandon", "join"])
def test_ended_sweep(disposal_case, mode, capsys):
    ports, team, tree, events = disposal_case
    team.m["land"] = {"enabled": True, "idle_hours": 0, "check_command": ["check"]}
    team.save_wo({"wo": "work", "zone": "app", "tree": str(tree), "workspace": "work", "bookmark": "zone/app"})
    ports.request_partners = lambda *args: []
    ports.timeout_error = TimeoutError
    ports.proc.programs["lsof"] = lambda _: (0, Result(0))
    if mode == "join":
        git = ports.proc.programs["git"]
        ports.proc.programs["git"] = lambda inv: (0, Result(0, b"commit\n")) if inv.argv[1:4] == ("rev-list", "HEAD", "--not") else git(inv)
        ports.proc.programs["check"] = lambda _: (0, Result(0, b'{"exit": 0, "findings": []}'))
        ports.run_tool = lambda argv, cwd=None: ports.proc.capture(argv, cwd=str(cwd) if cwd else None)
        ports.git_history.init(str(tree))
        ports.git_history.commit(str(tree), "base", allow_empty=True)
        ports.output = print
        ports.error = lambda text: print(text, file=ports.stderr())
        ports.file_lock = lambda *args: nullcontext()
        ports.zit_lock = lambda *args, **kwargs: nullcontext()
        ports.try_exclusive = object()
        ports.zone_set = lambda *args: None
        ports.join_base = lambda base: {}
        ports.not_joined = lambda *args: False
    ports.proc.programs["make"] = lambda inv: (events.append((inv.argv, inv.cwd)) or 0,
                                               Result(2 if inv.argv == ("make", "--no-print-directory", "-C", str(tree), "clean") else 0))
    finish_ended_folders(team, ports=ports)
    assert events == ([] if mode == "join" else [
        (('make', '-n', '--no-print-directory', '-C', str(tree), 'clean'), str(tree)),
        (('make', '--no-print-directory', '-C', str(tree), 'clean'), str(tree))])
    assert ports.files.is_dir(tree)
    assert ports.files.exists(team.wo_file("work"))
    assert not ports.files.exists(team.wo_file("work").with_suffix(".retired.json"))
    if mode == "join":
        assert team.wo("work")["joined"]
    else:
        assert team.wo("work")["make_clean"] == {"ran": True, "exit": 2, "bytes": 0,
                                                 "command": ["make", "--no-print-directory", "-C", str(tree), "clean"]}
    output = capsys.readouterr()
    lines = (output.out + output.err).splitlines()
    assert [line for line in lines if line.startswith("kept ")] == ([] if mode == "join" else [
        "kept work: make clean exited 2; folder-remove work removes it"])
