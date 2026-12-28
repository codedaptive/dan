# codechi:test zit
import importlib
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.checks.set_check import tool_check_set
from dan.landing.folders.join import cmd_join
from test_land_tool_check_set import set_setup
from test_land_tool_check_set_chain import advice, chain_case, change


@pytest.mark.parametrize("kind,member,target,refused,stale", [
    pytest.param("cycle", "B", "C", True, ("A", "B", "C"), id="cycle-upstream"),
    pytest.param("linear", "A", "C", True, ("B", "C"), id="linear-upstream"),
    pytest.param("pair", "B", "A", False, (), id="cycle-own-partner"),
    pytest.param("linear", "A", "B", False, (), id="linear-own-staleness"),
    pytest.param("two", "A", "B", False, (), id="two-member-own-staleness"),
    pytest.param("two", "missing", "B", False, (), id="folderless-upstream-pins"),
])
def test_cmd_join_chain(chain_case, capsys, monkeypatch, kind, member, target, refused, stale):
    case = chain_case(kind)
    assert tool_check_set(case.ports, case.team, "NAME") == 0
    if member == "missing":
        case.team.save_wo({**case.team.wo("A"), "tree": str(case.repo.parent / "missing")})
    else:
        change(case, member, True)
    capsys.readouterr()

    class ReachedCheckpoint(Exception):
        pass

    def checkpoint(*args):
        raise ReachedCheckpoint

    monkeypatch.setattr(importlib.import_module("dan.landing.folders.join"), "save_push_checkpoint", checkpoint)
    if refused:
        case.ports.history.join = Mock()
        with pytest.raises(SystemExit) as stop:
            cmd_join(case.ports, case.team, SimpleNamespace(wo=target))
        assert stop.value.code == 3
        output = capsys.readouterr().out
        assert "refused C" in output
        if kind == "linear":
            advice(case, output, stale)
            assert output.index("b:B") < output.index("c:C")
        case.ports.history.join.assert_not_called()
        return

    with pytest.raises(ReachedCheckpoint):
        cmd_join(case.ports, case.team, SimpleNamespace(wo=target))
    output = capsys.readouterr()
    assert "refused" not in output.out
    assert "Traceback" not in output.out + output.err
