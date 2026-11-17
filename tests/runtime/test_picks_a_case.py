"""Unit tests for selecting extracted shell case names."""
import importlib.util
import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import ModuleType

import pytest


_path = Path(__file__).resolve().parent / "picks_a_case.py"
_spec = importlib.util.spec_from_file_location("picks_a_case_under_test", _path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
picks_a_case = _module.picks_a_case


@pytest.fixture
def fake_helpers(monkeypatch):
    def install(runner_text, names, picked_names):
        checked = []
        calls = []
        check_module = ModuleType("check_names")
        picks_module = ModuleType("picks")

        def check_names(text):
            assert text == runner_text
            checked.append(text)
            return names

        def picks(selector, name):
            calls.append((selector, name))
            return name in picked_names

        check_module.check_names = check_names
        picks_module.picks = picks
        monkeypatch.setitem(sys.modules, "check_names", check_module)
        monkeypatch.setitem(sys.modules, "picks", picks_module)
        return checked, calls

    return install


def test_picks_any_name_and_passes_arguments(fake_helpers):
    checked, calls = fake_helpers("runner contents", ["first case", "second case"], {"second case"})
    assert picks_a_case("chosen selector", "runner contents") is True
    assert checked == ["runner contents"]
    assert calls == [("chosen selector", "first case"), ("chosen selector", "second case")]


def test_picks_no_names_returns_false(fake_helpers):
    checked, calls = fake_helpers("runner contents", ["first case", "second case"], set())
    assert picks_a_case("chosen selector", "runner contents") is False
    assert checked == ["runner contents"]
    assert calls == [("chosen selector", "first case"), ("chosen selector", "second case")]


def test_empty_names_returns_false(fake_helpers):
    checked, calls = fake_helpers("empty runner", [], set())
    assert picks_a_case("chosen selector", "empty runner") is False
    assert checked == ["empty runner"]
    assert calls == []


def test_unknown_name_picks_conservatively_without_calling_picks_on_none(fake_helpers):
    checked, calls = fake_helpers("unknown runner", ["known case", None], set())
    assert picks_a_case("chosen selector", "unknown runner") is True
    assert checked == ["unknown runner"]
    assert calls == [("chosen selector", "known case")]


@pytest.mark.parametrize(
    "picked_names,expected",
    [({"case name"}, 0), (set(), 1)],
    ids=["picked", "not-picked"],
)
def test_cli_exit_for_faked_helpers(tmp_path, monkeypatch, fake_helpers, picked_names, expected):
    runner = tmp_path / "runner.sh"
    runner.write_text("runner contents")
    checked, calls = fake_helpers("runner contents", ["case name"], picked_names)
    monkeypatch.setattr(sys, "argv", [str(_path), "chosen selector", str(runner)])
    monkeypatch.setattr(sys, "path", list(sys.path))
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(_path), run_name="__main__")
    assert exc.value.code == expected
    assert checked == ["runner contents"]
    assert calls == [("chosen selector", "case name")]


def test_cli_exit_for_unreadable_runner(tmp_path):
    result = subprocess.run(
        [sys.executable, str(_path), "walls", str(tmp_path / "missing.sh")],
        capture_output=True, text=True,
    )
    assert result.returncode == 2, result.stderr


def test_cli_exit_when_faked_helper_import_fails(tmp_path, monkeypatch, capsys):
    runner = tmp_path / "runner.sh"
    runner.write_text("runner contents")
    monkeypatch.setitem(sys.modules, "check_names", None)
    monkeypatch.setattr(sys, "argv", [str(_path), "chosen selector", str(runner)])
    monkeypatch.setattr(sys, "path", list(sys.path))
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(_path), run_name="__main__")
    assert exc.value.code == 2
    assert capsys.readouterr().err.startswith("picks_a_case.py: ")


def test_cli_exit_when_the_runner_cannot_be_decoded(tmp_path):
    # Invalid UTF-8 makes reading the runner raise UnicodeDecodeError, not OSError: still no decision, so exit 2, never
    # the 1 that lets cases_start.sh skip the run. PYTHONUTF8 fixes the decoding whatever the locale.
    runner = tmp_path / "runner.sh"
    runner.write_bytes(b'check "lane \xff walls" true\n')
    result = subprocess.run(
        [sys.executable, str(_path), "walls", str(runner)],
        env={**os.environ, "PYTHONUTF8": "1"}, capture_output=True, text=True,
    )
    assert result.returncode == 2, result.stderr
    assert result.stderr.startswith("picks_a_case.py: "), result.stderr
