# codechi:test zut
from types import SimpleNamespace

import dan.landing.review.publications as subject
import pytest
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize("rows, change, expected, named", [
    pytest.param([{"change_id": "mnop", "commit": "base", "landed": "merge"}], "mnop", "merge", (), id="taken"),
    pytest.param([{"change_id": "mnop", "commit": "base1", "landed": "merge"},
                  {"change_id": "mnop", "commit": "base2", "landed": "merge"}], "mnop", "merge", (), id="same-landed-twice"),
    pytest.param([{"change_id": "mnop", "commit": "base"}], "mnop", "base", (), id="missing-landed"),
    pytest.param([], "mnop", None, ("mnop",), id="none"),
    pytest.param([{"change_id": "mnop", "commit": "base", "landed": "merge1"},
                  {"change_id": "mnop", "commit": "base", "landed": "merge2"}],
                 "mnop", None, ("mnop", "merge1", "merge2"), id="different-landed"),
    pytest.param([{"change_id": "mnop", "commit": "base", "landed": "merge"}], "mno", None, ("mno",), id="prefix"),
])
def test_published_landed(ports, monkeypatch, capsys, rows, change, expected, named):
    monkeypatch.setattr(subject, "published_rows", lambda ports, team: rows)
    if expected is not None:
        assert subject.published_landed(ports, SimpleNamespace(), change) == expected
        assert capsys.readouterr().err == ""
    else:
        with pytest.raises(SystemExit) as error:
            subject.published_landed(ports, SimpleNamespace(), change)
        assert error.value.code == 5
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        assert all(value in lines[0] for value in named)
