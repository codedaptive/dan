"""share/codeteam_carried_refusal.py (Orc-Codegraph #4653, D559): the refusal text for a landing set that carries other
open work orders' commits. Unit tests (rule 11): a pure function over names."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_carried_refusal import carried_refusal


@pytest.mark.parametrize("members,carried,queued,tokens,absent", [
    pytest.param(["comment"], {"host": "0123456789abcdef"}, [],
                 ["comment", "host", "0123456789", "land comment --with host"], [], id="not-queued"),
    pytest.param(["comment"], {"host": "c2"}, ["host"],
                 ["comment", "host", "c2", "host is already queued", "run land again"], ["--with"], id="queued"),
    pytest.param(["a", "b"], {"host": "c2", "late": "c7"}, ["late"],
                 ["a, b", "host", "c2", "late", "c7", "land a --with b --with host", "late is already queued"],
                 [], id="mixed"),
])
def test_carried_refusal(members, carried, queued, tokens, absent):
    text = carried_refusal(members, carried, queued)
    for token in tokens:
        assert token in text
    for token in absent:
        assert token not in text
