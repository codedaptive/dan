"""Integration tests for the host view used by codeteam_jj."""

import importlib.util
import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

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


def _version_run(argv, **kwargs):
    assert argv[3:] == ["--version"]
    return SimpleNamespace(returncode=0, stdout="jj 0.47.1\n", stderr="")


def _record(repo):
    (repo / ".jj").mkdir(exist_ok=True)
    (repo / ".jj" / "codeteam-squash-zone-a").write_text("ID\n")
    (repo / "config.toml").write_text("")


def test_rework_raises_exported_error_with_retry(tmp_path, monkeypatch):
    jj = _load_jj("jj_host_view_exports")
    _record(tmp_path)
    monkeypatch.setattr(jj, "_log", lambda *args: "C1 current\nC2 behind\n")
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, tmp_path, "main", "zone-a", config=tmp_path / "config.toml",
                  run=_version_run, lock=lambda _: nullcontext())
    assert type(caught.value) is jj.Divergent
    assert isinstance(caught.value, jj.JjError)
    assert str(caught.value) == (
        "change ID is divergent: commits C1, C2; nothing moved: "
        "abandon the stale one (jj abandon <commit>), then run squash again"
    )


def test_separate_jj_loads_raise_separate_error_classes(tmp_path, monkeypatch):
    first = _load_jj("jj_host_view_first")
    second = _load_jj("jj_host_view_second")
    _record(tmp_path)
    for jj in (first, second):
        monkeypatch.setattr(jj, "_log", lambda *args: "C1 current\nC2 behind\n")

    errors = []
    for jj in (first, second):
        with pytest.raises(jj.JjError) as caught:
            jj.rework(tmp_path, tmp_path, "main", "zone-a", config=tmp_path / "config.toml",
                      run=_version_run, lock=lambda _: nullcontext())
        errors.append(caught.value)
        assert type(caught.value) is jj.Divergent
        assert isinstance(caught.value, jj.JjError)
        assert "then run squash again" in str(caught.value)
    assert not isinstance(errors[0], second.JjError)
    assert not isinstance(errors[0], second.Divergent)
    assert not isinstance(errors[1], first.JjError)
    assert not isinstance(errors[1], first.Divergent)


def test_squash_out_uses_live_log_from_each_jj_load(tmp_path, monkeypatch):
    first = _load_jj("jj_host_view_live_first")
    second = _load_jj("jj_host_view_live_second")
    _record(tmp_path)
    config = tmp_path / "config.toml"
    calls = []
    other_calls = []

    def fake(*args):
        calls.append(args)
        return "C1 current\n"

    def other_fake(*args):
        other_calls.append(args)
        return "C2 published\n"

    monkeypatch.setattr(first, "_log", fake)
    monkeypatch.setattr(second, "_log", other_fake)
    assert first.squash_out(tmp_path, tmp_path, "main", "zone-a", config=config, run=_version_run) == "ID"
    assert second.squash_out(tmp_path, tmp_path, "main", "zone-a", config=config, run=_version_run) is None
    template = ('commit_id ++ " " ++ if(self.contained_in("::main"), "published", '
                'if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')
    assert calls == [(tmp_path, "change_id(ID)", template, config, _version_run)]
    assert other_calls == [(tmp_path, "change_id(ID)", template, config, _version_run)]
