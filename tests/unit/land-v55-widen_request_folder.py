"""Unit contracts for widening a request folder on use."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch, sentinel

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_widen_request_folder_unit", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(monkeypatch):
    rec = {"zone": "app", "tree": "/request/tree", "paths": ["app", "README.md"]}
    team = SimpleNamespace(save_wo=Mock())
    target = Mock(return_value=["app", "README.md", "temperare.toml"])
    calls = []
    current = ["app", "README.md"]

    def jj(args, cwd, config, run):
        calls.append((args, cwd, config))
        if args == ["--version"]:
            return SimpleNamespace(stdout="jj 0.47.1\n")
        if "sparse" in args and "list" in args:
            return SimpleNamespace(stdout="\n".join(current) + "\n")
        if args[:2] == ["sparse", "set"]:
            return SimpleNamespace(stdout="")
        raise AssertionError(f"unexpected jj call: {args}")

    monkeypatch.setattr(cl, "zone_folder_paths", target)
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    return SimpleNamespace(rec=rec, team=team, target=target, calls=calls, current=current)


def sparse_sets(setup):
    return [(args, cwd, cfg) for args, cwd, cfg in setup.calls if args[:2] == ["sparse", "set"]]


def test_missing_root_file_is_added_and_record_saved(setup):
    added = cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg)

    assert added == ("temperare.toml",)
    assert sparse_sets(setup) == [(["sparse", "set", "--add", "temperare.toml"], "/request/tree", sentinel.cfg)]
    setup.target.assert_called_once_with(setup.team, "app", ["app", "README.md"])
    assert setup.rec["paths"] == ["app", "README.md", "temperare.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_unchanged_target_and_folder_neither_set_nor_save(setup):
    setup.target.return_value = ["app", "README.md"]

    assert cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg) == ()
    assert sparse_sets(setup) == []
    setup.team.save_wo.assert_not_called()


def test_stale_record_is_saved_without_setting_existing_path(setup):
    setup.current.append("temperare.toml")

    assert cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg) == ()
    assert sparse_sets(setup) == []
    assert setup.rec["paths"] == ["app", "README.md", "temperare.toml"]
    setup.team.save_wo.assert_called_once_with(setup.rec)


def test_sparse_set_failure_propagates_without_saving(setup, monkeypatch):
    jj = cl.codeteam_jj._jj

    def failing_jj(args, cwd, config, run):
        if args[:2] == ["sparse", "set"]:
            raise cl.codeteam_jj.JjError("set failed")
        return jj(args, cwd, config, run)

    monkeypatch.setattr(cl.codeteam_jj, "_jj", failing_jj)
    with pytest.raises(cl.codeteam_jj.JjError, match="set failed"):
        cl.widen_request_folder(setup.team, setup.rec, sentinel.cfg)
    setup.team.save_wo.assert_not_called()
    assert setup.rec["paths"] == ["app", "README.md"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
