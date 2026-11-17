import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "preflight_lookup_cli",
        ROOT / "bin" / "land_v55" / "session" / "preflight_lookup_cli.py",
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(
        Path=Path, preflight_lookup=Mock(return_value=(0, "")),
        codegraph_run=sentinel.codegraph_run,
    )
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def test_worktree_is_resolved_from_current_directory(module, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    module.preflight_lookup_cli(".", ["one.py"])

    assert module.host.preflight_lookup.call_args.args[0] == str(tmp_path.resolve())


def test_files_and_runner_are_passed_through(module):
    files = ["one.py", "dir/two.py"]

    module.preflight_lookup_cli(".", files)

    args = module.host.preflight_lookup.call_args.args
    assert args[1] is files
    assert args[2] is module.host.codegraph_run
    assert len(args) == 3
    assert module.host.preflight_lookup.call_args.kwargs == {}


def test_lookup_text_is_printed_exactly(module, capsys):
    module.host.preflight_lookup.return_value = (0, "a\nb\n")

    module.preflight_lookup_cli(".", [])

    assert capsys.readouterr().out == "a\nb\n"


@pytest.mark.parametrize("rc", [3, 0])
def test_lookup_return_code_is_preserved(module, rc):
    module.host.preflight_lookup.return_value = (rc, "")

    assert module.preflight_lookup_cli(".", []) == rc
