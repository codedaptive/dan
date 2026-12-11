from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_report_moved_zone", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_report_moved_zone_changed_delegates(monkeypatch, capsys, tmp_path):
    team = SimpleNamespace(dir=tmp_path, m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(status="moved", squash="changed", squash_commit="webnew", conflicts={})
    keep = Mock()
    monkeypatch.setattr(cl, "keep_moved_approval", keep, raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())

    cl.report_moved_zone(team, "zone/web", move, "main", "webchange", "webold")

    keep.assert_called_once_with(team, "zone/web", move, "main", "webchange", "webold")
    team.notify.assert_not_called()
    cl.save_approval.assert_not_called()
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("status,conflicts,squash,commit,paused,message", [
    pytest.param("moved", {"c1": ("a.py", "b.py"), "c2": ("c.py",)}, None, None, None,
                 "zone/web moved onto main, with conflicts in c1: a.py, b.py; c2: c.py", id="moved-conflicts"),
    pytest.param("moved", {}, "conflicted", "sq1", None, "zone/web moved onto main, with conflicts in sq1", id="moved-squash"),
    pytest.param("conflicted", {"c1": ("a.py",)}, None, None, None,
                 "zone/web not moved: conflicts to resolve in c1: a.py; it moves onto main at the next pass once none is left", id="refused"),
    pytest.param("conflicted", {"c1": ("validation/jin/a.json", ".jin/b")}, None, None, None,
                 "zone/web not moved: conflicts in receipt files only in c1: validation/jin/a.json, .jin/b; "
                 "these are receipts, not work: each takes main's version, or is removed where main has none, "
                 "through ccwuji resolve --actor <name> in the zone folder; "
                 "it moves onto main at the next pass once none is left", id="refused-receipts-root"),
    pytest.param("conflicted", {}, None, None, {"commit": "p1", "onto": "o1", "files": ["validation/jin/a.json"]},
                 "zone/web not moved: conflicts in receipt files only in p1: validation/jin/a.json; "
                 "these are receipts, not work: each takes main's version, or is removed where main has none, "
                 "through ccwuji resolve --actor <name> in the zone folder; "
                 "its replay of p1 onto o1 is paused in {folder}; "
                 "it moves onto main at the next pass once none is left", id="refused-paused-receipts"),
    pytest.param("conflicted", {"c1": ("pkg/validation/jin/a.json",)}, None, None, None,
                 "zone/web not moved: conflicts to resolve in c1: pkg/validation/jin/a.json; "
                 "it moves onto main at the next pass once none is left", id="refused-code-nested"),
    pytest.param("conflicted", {"c1": ("validation/jin/a.json", "a.py")}, None, None, None,
                 "zone/web not moved: conflicts to resolve in c1: validation/jin/a.json, a.py; "
                 "it moves onto main at the next pass once none is left", id="refused-receipt-and-code"),
    pytest.param("conflicted", {}, None, "sq1", None,
                 "zone/web not moved: conflicts to resolve in sq1; it moves onto main at the next pass once none is left", id="refused-squash"),
    pytest.param("conflicted", {}, None, None, None,
                 "zone/web not moved: conflicts to resolve, none listed; it moves onto main at the next pass once none is left", id="refused-none-listed"),
    pytest.param("conflicted", {}, None, None,
                 {"commit": "p1", "onto": "o1", "files": ["a.py", "docs/b c.md", "zone x.py"]},
                 "zone/web not moved: conflicts to resolve in p1: a.py, docs/b c.md, zone x.py; "
                 "its replay of p1 onto o1 is paused in {folder}; "
                 "it moves onto main at the next pass once none is left", id="refused-paused-files"),
    pytest.param("conflicted", {}, None, None, {"commit": "p1", "onto": "o1", "files": []},
                 "zone/web not moved: conflicts to resolve, none listed; its replay of p1 onto o1 is paused in {folder}; "
                 "it moves onto main at the next pass once none is left", id="refused-paused-no-files"),
    pytest.param("conflicted", {}, None, None, {"commit": "p1"},
                 "zone/web not moved: conflicts to resolve, none listed; it moves onto main at the next pass once none is left",
                 id="refused-paused-fields-missing"),
    pytest.param("conflicted", {"c1": ("file1", "file2")}, None, None, {"commit": "c1", "onto": "o1", "files": ["file1"]},
                 "zone/web not moved: conflicts to resolve in c1: file1, file2; its replay of c1 onto o1 is paused in {folder}; "
                 "it moves onto main at the next pass once none is left", id="refused-newly-paused"),
    pytest.param("conflicted", {}, None, "sq1", {"commit": "p1", "onto": "o1", "files": ["a.py"]},
                 "zone/web not moved: conflicts to resolve in sq1; it moves onto main at the next pass once none is left",
                 id="refused-squash-over-paused"),
    pytest.param("moved", {}, None, None, None, None, id="plain-moved"),
])
def test_report_moved_zone_conflicts(status, conflicts, squash, commit, paused, message, tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, repo=Path("repo"), notify=Mock(), c=lambda key, default: default)
    (tmp_path / "zwt" / "web").mkdir(parents=True)
    monkeypatch.setattr(cl.codeteam_jj, "codeteam_ccwuji", lambda args, folder, **kw: {
        "ok": True, "paused": paused if folder == tmp_path / "zwt" / "web" else None})
    move = SimpleNamespace(status=status, conflicts=conflicts, squash=squash, squash_commit=commit)
    cl.report_moved_zone(team, "zone/web", move, "main", None, None)
    if message is None:
        team.notify.assert_not_called()
    else:
        team.notify.assert_called_once_with("Coord-web", "REQUEST", message.format(folder=tmp_path / "zwt" / "web"))


@pytest.mark.parametrize("passes, expected", [
    pytest.param([("conflicted", {"c1": ("a.py",), "c2": ("b.py",)})],
                 [True], id="first-set"),
    pytest.param([("conflicted", {"c1": ("a.py",), "c2": ("b.py",)}),
                  ("conflicted", {"c2": ("other.py",), "c1": ("a.py",)})],
                 [True, False], id="same-set"),
    pytest.param([("conflicted", {"c1": ("a.py",), "c2": ("b.py",)}),
                  ("conflicted", {"c1": ("a.py",)})],
                 [True, True], id="changed-set"),
    pytest.param([("conflicted", {"c1": ("a.py",)}), ("moved", {}),
                  ("conflicted", {"c1": ("a.py",)})],
                 [True, False, True], id="moved-clears-set"),
    pytest.param([("moved", {"c1": ("a.py",)}), ("moved", {"c1": ("a.py",)})],
                 [True, True], id="moved-conflicts-always-sent"),
])
def test_report_moved_zone_requests_per_conflict_set(tmp_path, passes, expected):
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, repo=Path("repo"), notify=Mock(), c=lambda key, default: default)
    sent = []
    for status, conflicts in passes:
        team.notify.reset_mock()
        move = SimpleNamespace(status=status, conflicts=conflicts, squash=None, squash_commit=None)
        cl.report_moved_zone(team, "zone/web", move, "main", None, None)
        sent.append(bool(team.notify.call_count))
        if team.notify.call_count:
            assert team.notify.call_count == 1
            assert team.notify.call_args.args[:2] == ("Coord-web", "REQUEST")
    assert sent == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
