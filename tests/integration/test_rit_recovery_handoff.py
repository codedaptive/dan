# codechi:test rit
from argparse import Namespace
from io import StringIO
from types import SimpleNamespace

import pytest

from codeteam2.handoff_body import handoff_body
from dan.cli.cmd_handoff import cmd_handoff

from recovery_helpers.cold_start_case import cold_start_case


def _handoff(case: SimpleNamespace, text: str | None = None) -> str:
    case.output.seek(0)
    case.output.truncate(0)
    args = Namespace(cmd="handoff", read="" if text is None else None, text="")
    handoff_body(args, StringIO("" if text is None else text))
    cmd_handoff(case.ports, case.team, object(), args)
    return case.output.getvalue()


@pytest.mark.parametrize("case", ["same-product-other-team", "empty-stdin", "whitespace-stdin"])
def test_rit_cmd_handoff_team_memory_preserves_recovery(
    cold_start_case: SimpleNamespace, case: str,
) -> None:
    first, second = cold_start_case.first, cold_start_case.second
    original = "Backporter: promotion frozen; question remains open; publication already sent; next inspect candidate"
    _handoff(first, original)
    assert _handoff(first) == original + "\n"

    if case == "same-product-other-team":
        unrelated = "Other team Backporter: unrelated candidate and completed publication"
        _handoff(second, unrelated)
        assert _handoff(first) == original + "\n"
        assert _handoff(second) == unrelated + "\n"
    else:
        with pytest.raises(SystemExit):
            _handoff(first, "" if case == "empty-stdin" else " \n\t")
        assert _handoff(first) == original + "\n"
