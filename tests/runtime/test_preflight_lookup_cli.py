from types import SimpleNamespace
from unittest.mock import Mock, call, sentinel

import pytest


@pytest.fixture
def module(preflight_lookup_cli_module):
    return preflight_lookup_cli_module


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


def test_lookup_text_is_printed_exactly(module, capsys):
    module.host.preflight_lookup.return_value = (0, "a\nb\n")

    module.preflight_lookup_cli(".", [])

    assert capsys.readouterr().out == "a\nb\n"


@pytest.mark.parametrize("rc", [3, 0])
def test_lookup_return_code_is_preserved(module, rc):
    module.host.preflight_lookup.return_value = (rc, "")

    assert module.preflight_lookup_cli(".", []) == rc


@pytest.fixture
def pure_module(load_session_module):
    return load_session_module("preflight_lookup_cli", SimpleNamespace(
        Path=Mock(), preflight_lookup=Mock(), record_plan=Mock(),
        codegraph_run=sentinel.codegraph_run, seed_index=sentinel.seed_index,
        seed_index_enabled=Mock(return_value=True), os=SimpleNamespace(environ={}),
    ))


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
