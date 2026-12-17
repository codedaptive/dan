# codechi:test zit
import sys
from types import SimpleNamespace
from unittest.mock import ANY, Mock, call

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.planning import Planning, codegraph_run


@pytest.fixture
def pure_module():
    files = FakeFiles("/resolved/tree", clock=FakeClock())
    files.resolve = Mock(return_value="/resolved/tree")
    files.exists = Mock(return_value=False)
    cli = Planning(SimpleNamespace(files=files, stdout=lambda: sys.stdout))
    cli.preflight_lookup, cli.record_plan = Mock(), Mock()
    return cli


@pytest.mark.parametrize(("files", "recorded", "rc", "output", "expected_exit", "expected_stdout"), [
    pytest.param(["a.py"], True, 3, "fallback\n", 0,
                 "fallback\nNOTE codegraph: /resolved/tree gave no codegraph result; plan recorded; check the radius with the rg fallback above\n",
                 id="recorded-fallback"),
    pytest.param(["a.py"], False, 3, "fallback\n", 3, "fallback\n", id="unrecorded-fallback"),
    pytest.param(["b.py", "a.py"], True, 2, "lookup output\n", 2, "lookup output\n", id="records-2"),
    pytest.param([], False, 2, "no files\n", 2, "no files\n", id="empty-files"),
    pytest.param(["b.py", "a.py"], False, 0, "lookup output\n", 1, "lookup output\n", id="not-recorded-0"),
])
def test_preflight_lookup_cli(pure_module, capsys, files, recorded, rc, output, expected_exit, expected_stdout):
    module = pure_module
    module.preflight_lookup.return_value = (rc, output)
    module.record_plan.return_value = recorded
    manager = Mock()
    manager.attach_mock(module.record_plan, "record_plan")
    manager.attach_mock(module.preflight_lookup, "preflight_lookup")

    result = module.preflight_lookup_cli("relative/tree", files)

    expected = [call.record_plan("/resolved/tree", files)] if files else []
    expected.append(call.preflight_lookup(
        "/resolved/tree", files, ANY, False,
    ))
    assert manager.mock_calls == expected
    runner = module.preflight_lookup.call_args.args[2]
    assert runner.func is codegraph_run and runner.args == (module.ports,)
    assert result == expected_exit
    assert capsys.readouterr().out == expected_stdout
