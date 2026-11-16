"""Integration tests for the host view used by codeteam_jj."""

import importlib.util
import os
from pathlib import Path

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
]


def _load_jj(name):
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).resolve().parents[3] / "share" / "codeteam_jj.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_jj_does_not_export_host_class():
    jj = _load_jj("jj_host_view_absent")
    assert getattr(jj, "_Host", None) is None


def test_divergent_exports_use_the_host_errors():
    jj = _load_jj("jj_host_view_exports")
    assert jj.Divergent is jj._divergent.Divergent
    assert issubclass(jj.Divergent, jj.JjError)
    assert jj._divergent.host.JjError is jj.JjError
    assert jj._divergent.host.FoldersOpen is jj.FoldersOpen


def test_separate_jj_loads_have_separate_divergent_error_classes():
    first = _load_jj("jj_host_view_first")
    second = _load_jj("jj_host_view_second")
    assert issubclass(first._divergent.Divergent, first.JjError)
    assert issubclass(second._divergent.Divergent, second.JjError)
    assert not issubclass(first._divergent.Divergent, second.JjError)
    assert not issubclass(second._divergent.Divergent, first.JjError)


def test_read_place_uses_live_log_from_its_own_jj_load(tmp_path, monkeypatch):
    first = _load_jj("jj_host_view_live_first")
    second = _load_jj("jj_host_view_live_second")
    config = tmp_path / "config.toml"
    calls = []
    other_calls = []

    def fake(*args):
        calls.append(args)
        return "C1 current\n"

    def other_fake(*args):
        other_calls.append(args)
        return "C2 behind\n"

    monkeypatch.setattr(first, "_log", fake)
    monkeypatch.setattr(second, "_log", other_fake)
    assert first._divergent.host._log is fake
    assert second._divergent.host._log is other_fake
    assert first._divergent._read_place(tmp_path, "ID", "main", config, run=None) == ("current", "C1")
    assert second._divergent._read_place(tmp_path, "ID", "main", config, run=None) == ("behind", "C2")
    template = ('commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
                'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')
    assert calls == [(tmp_path, "change_id(ID)", template, config, None)]
    assert other_calls == [(tmp_path, "change_id(ID)", template, config, None)]
