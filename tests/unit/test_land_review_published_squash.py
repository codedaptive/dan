# codechi:test zut
import json
from types import SimpleNamespace

import dan.landing.review.published_landed as subject
import pytest
from dan.paths.landing import PUBLISHED_FILE
from land_review_cases import review_ports  # noqa: F401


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
def test_published_landed(ports, tmp_path, capsys, rows, change, expected, named):
    team = SimpleNamespace(dir=tmp_path)
    ports.files.write_text(team.dir / PUBLISHED_FILE, "".join(json.dumps(row) + "\n" for row in rows))
    if expected is not None:
        assert subject.published_landed(ports, team, change) == expected
        assert capsys.readouterr().err == ""
    else:
        with pytest.raises(SystemExit) as error:
            subject.published_landed(ports, team, change)
        assert error.value.code == 5
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        assert lines[0].startswith(f"{change}: ")
        assert all(value in lines[0] for value in named)
