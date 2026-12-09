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

    cl.report_moved_zone(team, "zone/web", move, "main", "webchange", "webold", Path("cfg"))

    keep.assert_called_once_with(team, "zone/web", move, "main", "webchange", "webold", Path("cfg"))
    team.notify.assert_not_called()
    cl.save_approval.assert_not_called()
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("status,conflicts,squash,commit,message,hint", [
    pytest.param("moved", {"c1": ("a.py", "b.py"), "c2": ("c.py",)}, None, None,
                 "zone/web moved onto main, with conflicts in c1: a.py, b.py; c2: c.py", None, id="moved-conflicts"),
    pytest.param("moved", {}, "conflicted", "sq1", "zone/web moved onto main, with conflicts in sq1", None, id="moved-squash"),
    pytest.param("conflicted", {"c1": ("a.py",)}, None, None,
                 "zone/web not moved: conflicts to resolve in c1: a.py; it moves onto main at the next pass once none is left", None, id="refused"),
    pytest.param("conflicted", {"c1": ("validation/jin/a.json", ".jin/b")}, None, None,
                 "zone/web not moved: conflicts in receipt files only in c1: validation/jin/a.json, .jin/b; "
                 "these are receipts, not work: the zone takes main's receipts, and Wuji 0.9.3 settles them itself; "
                 "it moves onto main at the next pass once none is left", None, id="refused-receipts-root"),
    pytest.param("conflicted", {"c1": ("pkg/validation/jin/x.json",), "c2": ("pkg/.jin/y",)}, None, None,
                 "zone/web not moved: conflicts in receipt files only in c1: pkg/validation/jin/x.json; c2: pkg/.jin/y; "
                 "these are receipts, not work: the zone takes main's receipts, and Wuji 0.9.3 settles them itself; "
                 "it moves onto main at the next pass once none is left; HINT", "HINT", id="refused-receipts-nested-fold"),
    pytest.param("conflicted", {"c1": ("validation/jin/a.json", "a.py")}, None, None,
                 "zone/web not moved: conflicts to resolve in c1: validation/jin/a.json, a.py; "
                 "it moves onto main at the next pass once none is left", None, id="refused-receipt-and-code"),
    pytest.param("conflicted", {"c1": ("a.py",), "c2": ("b.py",)}, None, None,
                 "zone/web not moved: conflicts to resolve in c1: a.py; c2: b.py; it moves onto main at the next pass once none is left; HINT", "HINT", id="refused-fold"),
    pytest.param("conflicted", {}, None, "sq1",
                 "zone/web not moved: conflicts to resolve in sq1; it moves onto main at the next pass once none is left", None, id="refused-squash"),
    pytest.param("conflicted", {}, None, None,
                 "zone/web not moved: conflicts to resolve, none listed; it moves onto main at the next pass once none is left", None, id="refused-none-listed"),
    pytest.param("moved", {}, None, None, None, None, id="plain-moved"),
])
def test_report_moved_zone_conflicts(status, conflicts, squash, commit, message, hint, monkeypatch, tmp_path):
    team = SimpleNamespace(dir=tmp_path, repo=Path("repo"), notify=Mock(), c=lambda key, default: default)
    fold_hint = Mock(return_value=hint)
    monkeypatch.setattr(cl, "fold_hint", fold_hint, raising=False)
    move = SimpleNamespace(status=status, conflicts=conflicts, squash=squash, squash_commit=commit)
    cl.report_moved_zone(team, "zone/web", move, "main", None, None, Path("cfg"))
    if message is None:
        team.notify.assert_not_called()
    else:
        team.notify.assert_called_once_with("Coord-web", "REQUEST", message)
    if hint:
        fold_hint.assert_called_once_with(team.repo, "zone/web", "c1", Path("cfg"))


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
def test_report_moved_zone_requests_per_conflict_set(tmp_path, monkeypatch, passes, expected):
    team = SimpleNamespace(dir=tmp_path, repo=Path("repo"), notify=Mock(), c=lambda key, default: default)
    monkeypatch.setattr(cl, "fold_hint", Mock(return_value=None))
    sent = []
    for status, conflicts in passes:
        team.notify.reset_mock()
        move = SimpleNamespace(status=status, conflicts=conflicts, squash=None, squash_commit=None)
        cl.report_moved_zone(team, "zone/web", move, "main", None, None, Path("cfg"))
        sent.append(bool(team.notify.call_count))
        if team.notify.call_count:
            assert team.notify.call_count == 1
            assert team.notify.call_args.args[:2] == ("Coord-web", "REQUEST")
    assert sent == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
