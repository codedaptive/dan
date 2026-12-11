"""Join's carry of ccjin receipts, and join's lock order and set-changed exit."""
import importlib
import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_join_unit")


@pytest.mark.parametrize("root_files,status,paths", [
    ([], "", None),
    (["jin.toml"], " M validation/jin/modified.json\n?? validation/jin/new.json\n"
     " D validation/jin/deleted.json\n",
     ["validation/jin/modified.json", "validation/jin/new.json", "validation/jin/deleted.json"]),
    (["jin.toml"], " M validation/jin/modified.json\n M app/file\n", []),
    (["jin.toml"], " M app/file\n", []),
], ids=["no-ccjin", "receipt-changes", "receipts-and-other-work", "no-receipt-changes"])
def test_carry_receipts_ccwuji(tmp_path, monkeypatch, root_files, status, paths):
    team = SimpleNamespace(c=lambda key, default: root_files)
    git = Mock(return_value=SimpleNamespace(stdout=status))
    save = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "_git", git)
    monkeypatch.setattr(cl.codeteam_jj, "save_paths", save)
    cl.carry_receipts(team, {"tree": str(tmp_path)})
    if paths is None:
        git.assert_not_called()
    else:
        git.assert_called_once_with(["status", "--porcelain", "-uall", "--no-renames"], tmp_path)
    if paths:
        save.assert_called_once_with(tmp_path, paths, "receipts")
    else:
        save.assert_not_called()


@pytest.mark.parametrize(
    "zone,members,partners,changed,expected_exit,expected_locks,expected_with",
    [
        ("app", None, [], None, None, ["zone/app"], ()),
        ("app", None, [], "paused", 2, ["zone/app"], ()),
        ("web", ["web", "app", "db"], ["app/wo2", "db"], None, None,
         ["zone/app", "zone/db", "zone/web"], ("app/rwt-wo2", "db")),
        ("web", ["web", "app"], [], "members", 3, ["zone/app", "zone/web"], None),
        ("app", ["app", "web"], ["web"], "ended", 3, ["zone/app", "zone/web"], None),
        ("app", ["app", "web"], ["web"], "renamed", 3, ["zone/app", "zone/web"], None),
    ],
    ids=["no-set-no-partners", "paused-join", "member-and-partner-order", "set-changed-mid-join",
         "set-ended-mid-join", "set-renamed-mid-join"],
)
def test_join_lock_order(tmp_path, monkeypatch, capsys, zone, members, partners, changed,
                         expected_exit, expected_locks, expected_with):
    team = importlib.import_module("land-v55-setup").FakeTeam(cl, tmp_path)
    team.save_wo({"wo": "wo1", "zone": zone, "tree": str(tmp_path / "tree"),
                  "workspace": "wo1", "bookmark": f"zone/{zone}", "partners": partners})
    sets_file = team.dir / cl.SETS_FILE

    def write_set(zones, name="set1"):
        sets_file.write_text(json.dumps({name: {"members": [
            {"zone": member, "wo": "wo1"} for member in zones
        ]}}))

    if members is not None:
        write_set(members)

    events = []
    held = []
    held_at_join = []

    @contextmanager
    def zit_lock(repo, key):
        assert repo == team.repo
        events.append(("enter", key))
        held.append(key)
        if len(events) == 1:
            if changed == "members":
                write_set(["web", "app", "db"])
            elif changed == "ended":
                sets_file.write_text(json.dumps({}))
            elif changed == "renamed":
                write_set(members, "set2")
        try:
            yield
        finally:
            events.append(("exit", key))
            held.remove(key)

    def join(*args, **kwargs):
        held_at_join.append(set(held))
        return SimpleNamespace(status="joined", conflicts={}, warning=None)

    join_mock = Mock(side_effect=join)
    if changed == "paused":
        error = cl.codeteam_jj.JjError("refused")
        error.answer = {"verb": "join", "ok": False, "outcome": "zone-paused", "exit": 3,
                        "lines": ["zone b is paused in /x/zwt/b: after-publish left its replay onto origin conflicted",
                                  "nothing was squashed and no ref moved"],
                        "owner": "the zone's coordinator", "paused_folder": "/x/zwt/b"}
        join_mock.side_effect = error
    monkeypatch.setattr(cl.codeteam_jj, "codeteam_ccwuji", Mock(return_value={"outcome": "paused", "paused": {
        "commit": "e95b43d1", "onto": "3a90a7ff", "files": ["shared.txt"]}}))
    for name, value in (
        ("require_v55", None), ("runs_ccjin", False), ("carry_receipts", None),
        ("uncommitted", ""), ("zone_boundary", "boundary"),
        ("git", SimpleNamespace(stdout="boundary\n")),
        ("remove_request_tree", None), ("retire_request", None),
    ):
        monkeypatch.setattr(cl, name, Mock(return_value=value))
    monkeypatch.setattr(cl, "require_tool_check", Mock(return_value={"tree": "tree", "own_diff": "a" * 64,
                                                                    "exit": 0}), raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", zit_lock)
    monkeypatch.setattr(cl.codeteam_jj, "join", join_mock)

    exit_code = None
    try:
        cl.cmd_join(team, SimpleNamespace(wo="wo1"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == expected_exit
    if changed == "paused":
        output = capsys.readouterr().out.splitlines()
        assert "/x/zwt/b" in output[0]
        assert "  shared.txt" in output
        return
    assert [key for event, key in events if event == "enter"] == expected_locks
    if expected_with is None:
        join_mock.assert_not_called()
    else:
        join_mock.assert_called_once()
        assert held_at_join == [set(expected_locks)]
        assert "with_" in join_mock.call_args.kwargs
        assert tuple(join_mock.call_args.kwargs["with_"]) == expected_with


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
