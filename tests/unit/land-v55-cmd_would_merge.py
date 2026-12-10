"""Would-merge includes the other squashes held by the same named set."""
import importlib
import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_would_merge_sets")


@pytest.mark.parametrize("case, partners", [
    ("all", ["commit-b", "commit-c"]),
    ("missing", ["commit-c"]),
    ("outside", []),
])
def test_cmd_would_merge_named_set(tmp_path, monkeypatch, capsys, case, partners):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, integration="integration")
    (tmp_path / cl.SETS_FILE).write_text(json.dumps({"pair": {
        "members": [{"zone": "b", "wo": "wb"}, {"zone": "a", "wo": "wa"},
                    {"zone": "c", "wo": "wc"}],
        "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))
    change = "D" if case == "outside" else "A"
    commits = {"a": "commit-a", "b": None if case == "missing" else "commit-b",
               "c": "commit-c", "d": "commit-d"}
    jj = SimpleNamespace(resolve_revision=Mock(return_value=(change, f"commit-{change.lower()}")),
                         would_merge=Mock(return_value=SimpleNamespace(clean=True, paths=[])))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "jj_failures", lambda what: nullcontext())
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["a", "b", "c", "d"])
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone: zone.upper() if commits[zone] else None)
    monkeypatch.setattr(cl, "zone_squash_commit", lambda team, zone: commits[zone])
    monkeypatch.setattr(cl, "zone_at_commit", lambda team, commit, what: commit[-1])
    try:
        cl.cmd_would_merge(team, SimpleNamespace(change=change))
    except SystemExit as exc:
        pytest.fail(f"would-merge exited {exc.code}")
    args, kwargs = jj.would_merge.call_args
    assert args[:3] == (tmp_path, "integration", f"commit-{change.lower()}")
    assert kwargs.get("partners", []) == partners
    if case == "missing":
        assert "b" in capsys.readouterr().out.split()
