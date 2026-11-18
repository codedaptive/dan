import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, sentinel

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def module(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location(
        "preflight_lookup_cli",
        ROOT / "bin" / "land_v55" / "session" / "preflight_lookup_cli.py",
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(
        Path=Path, preflight_lookup=Mock(return_value=(0, "")), record_plan=Mock(),
        codegraph_run=sentinel.codegraph_run, seed_index=sentinel.seed_index,
        seed_index_enabled=Mock(return_value=True), os=SimpleNamespace(environ={}),
    )
    monkeypatch.chdir(tmp_path)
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
    assert len(args) == 5
    assert module.host.preflight_lookup.call_args.kwargs == {}


def test_existing_database_passes_indexed_without_reading_switch(module, tmp_path):
    (tmp_path / ".codegraph").mkdir()
    (tmp_path / ".codegraph" / "codegraph.db").touch()
    files = ["one.py"]
    module.host.os.environ["CODETEAM_MANIFEST"] = "team.toml"

    module.preflight_lookup_cli(".", files)

    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), files, sentinel.codegraph_run, True, sentinel.seed_index,
    )
    module.host.seed_index_enabled.assert_not_called()


@pytest.mark.parametrize("enabled", [True, False])
def test_missing_database_uses_manifest_switch(module, tmp_path, enabled):
    files = ["one.py"]
    module.host.os.environ["CODETEAM_MANIFEST"] = "team.toml"
    module.host.seed_index_enabled.return_value = enabled

    module.preflight_lookup_cli(str(tmp_path), files)

    module.host.seed_index_enabled.assert_called_once_with("team.toml")
    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), files, sentinel.codegraph_run, False, sentinel.seed_index if enabled else None,
    )


def test_missing_database_unset_manifest_checks_none(module, tmp_path):
    module.preflight_lookup_cli(".", ["one.py"])

    module.host.seed_index_enabled.assert_called_once_with(None)
    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), ["one.py"], sentinel.codegraph_run, False, sentinel.seed_index,
    )


def test_codegraph_directory_without_database_is_missing(module, tmp_path):
    (tmp_path / ".codegraph").mkdir()
    module.host.os.environ["CODETEAM_MANIFEST"] = "team.toml"

    module.preflight_lookup_cli(".", ["one.py"])

    module.host.seed_index_enabled.assert_called_once_with("team.toml")
    module.host.preflight_lookup.assert_called_once_with(
        str(tmp_path.resolve()), ["one.py"], sentinel.codegraph_run, False, sentinel.seed_index,
    )


def test_lookup_text_is_printed_exactly(module, capsys):
    module.host.preflight_lookup.return_value = (0, "a\nb\n")

    module.preflight_lookup_cli(".", [])

    assert capsys.readouterr().out == "a\nb\n"


@pytest.mark.parametrize("rc", [3, 0])
def test_lookup_return_code_is_preserved(module, rc):
    module.host.preflight_lookup.return_value = (rc, "")

    assert module.preflight_lookup_cli(".", []) == rc


@pytest.fixture
def pure_module(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec = importlib.util.spec_from_file_location(
        "preflight_lookup_cli",
        ROOT / "bin" / "land_v55" / "session" / "preflight_lookup_cli.py",
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(
        Path=Mock(), preflight_lookup=Mock(), record_plan=Mock(),
        codegraph_run=sentinel.codegraph_run, seed_index=sentinel.seed_index,
        seed_index_enabled=Mock(return_value=True), os=SimpleNamespace(environ={}),
    )
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("rc", [0, 2, 3])
def test_records_resolved_files_before_lookup_for_each_result(pure_module, capsys, rc):
    module = pure_module
    path = Mock()
    path.resolve.return_value = "/resolved/tree"
    path.exists.return_value = False
    module.host.Path = Mock(return_value=path)
    module.host.preflight_lookup.return_value = (rc, "lookup output\n")
    manager = Mock()
    manager.attach_mock(module.host.record_plan, "record_plan")
    manager.attach_mock(module.host.preflight_lookup, "preflight_lookup")
    files = ["b.py", "a.py"]

    result = module.preflight_lookup_cli("relative/tree", files)

    assert manager.mock_calls == [
        call.record_plan("/resolved/tree", ["b.py", "a.py"]),
        call.preflight_lookup(
            "/resolved/tree", ["b.py", "a.py"], sentinel.codegraph_run, False, sentinel.seed_index,
        ),
    ]
    assert result == rc
    assert capsys.readouterr().out == "lookup output\n"


def test_empty_files_are_not_recorded(pure_module, capsys):
    module = pure_module
    path = Mock()
    path.resolve.return_value = "/resolved/tree"
    path.exists.return_value = False
    module.host.Path = Mock(return_value=path)
    module.host.preflight_lookup.return_value = (2, "no files\n")
    manager = Mock()
    manager.attach_mock(module.host.record_plan, "record_plan")
    manager.attach_mock(module.host.preflight_lookup, "preflight_lookup")

    result = module.preflight_lookup_cli("relative/tree", [])

    assert manager.mock_calls == [
        call.preflight_lookup("/resolved/tree", [], sentinel.codegraph_run, False, sentinel.seed_index),
    ]
    assert result == 2
    assert capsys.readouterr().out == "no files\n"
