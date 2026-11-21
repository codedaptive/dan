from types import SimpleNamespace
from unittest.mock import Mock, call, sentinel

import pytest


@pytest.fixture
def pure_module(load_session_module):
    return load_session_module("preflight_lookup_cli", SimpleNamespace(
        Path=Mock(), preflight_lookup=Mock(return_value=(0, "")), record_plan=Mock(),
        codegraph_run=sentinel.codegraph_run, seed_index=sentinel.seed_index,
        seed_index_enabled=Mock(return_value=True), os=SimpleNamespace(environ={}),
    ))


@pytest.mark.parametrize(("files", "rc", "output"), [
    pytest.param(["b.py", "a.py"], 0, "lookup output\n", id="records-0"),
    pytest.param(["b.py", "a.py"], 2, "lookup output\n", id="records-2"),
    pytest.param(["b.py", "a.py"], 3, "lookup output\n", id="records-3"),
    pytest.param([], 2, "no files\n", id="empty-files"),
])
def test_preflight_lookup_cli(pure_module, capsys, files, rc, output):
    module = pure_module
    path = Mock()
    path.resolve.return_value = "/resolved/tree"
    path.exists.return_value = False
    module.host.Path = Mock(return_value=path)
    module.host.preflight_lookup.return_value = (rc, output)
    manager = Mock()
    manager.attach_mock(module.host.record_plan, "record_plan")
    manager.attach_mock(module.host.preflight_lookup, "preflight_lookup")

    result = module.preflight_lookup_cli("relative/tree", files)

    expected = [call.record_plan("/resolved/tree", files)] if files else []
    expected.append(call.preflight_lookup(
        "/resolved/tree", files, sentinel.codegraph_run, False, sentinel.seed_index,
    ))
    assert manager.mock_calls == expected
    assert result == rc
    assert capsys.readouterr().out == output


def test_files_and_runner_are_passed_through(pure_module):
    module = pure_module
    files = ["one.py", "dir/two.py"]
    module.preflight_lookup_cli(".", files)
    args = module.host.preflight_lookup.call_args.args
    assert args[1] is files
    assert args[2] is module.host.codegraph_run
    assert len(args) == 5
    assert module.host.preflight_lookup.call_args.kwargs == {}
