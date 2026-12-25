# codechi:test zit
import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_record import QuestionRecord
from dan.model.team_memory_error import TeamMemoryError


@pytest.mark.parametrize(
    ("outcome", "who", "text", "expected"),
    [
        ("answered", "D", "Yes", b"- q2 | 2026-01-02 B | Second? | 2026-01-05 answered by D: Yes\n"),
        ("withdrawn", "E", "moot", b"- q2 | 2026-01-02 B | Second? | 2026-01-05 withdrawn by E: moot\n"),
    ],
)
def test_close_writes_closed_line(tmp_path, outcome, who, text, expected):
    memory = TeamMemoryFiles(LocalFiles(), tmp_path)
    memory.ask(QuestionRecord("q2", "2026-01-02", "B", "Second?"))
    memory.close("q2", outcome, text, "2026-01-05", who)
    assert (tmp_path / "questions-closed.md").read_bytes() == expected


def test_decide_writes_decision_files(tmp_path):
    memory = TeamMemoryFiles(LocalFiles(), tmp_path)
    memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old"))
    memory.decide(Decision("Other", "2026-01-02", "B", "Untouched"))
    memory.decide(Decision("Release Plan", "2026-01-03", "C", "New"))
    assert (tmp_path / "ledger" / "decisions.md").read_bytes() == (
        b"- Other | 2026-01-02 | B | Untouched\n- Release Plan | 2026-01-03 | C | New\n"
    )
    assert (tmp_path / "ledger" / "decisions-replaced.md").read_bytes() == (
        b"- Release Plan | 2026-01-01 | A | Old | replaced 2026-01-03\n"
    )


def test_write_handoff_writes_file(tmp_path):
    memory = TeamMemoryFiles(LocalFiles(), tmp_path, now=lambda: 1767270030.0)
    memory.write_handoff(Handoff("A", "2020-01-01T00:00:00Z", "First"))
    assert (tmp_path / "ledger" / "handoffs" / "A.md").read_bytes() == b"2026-01-01T12:20:30Z\nFirst"


def test_set_milestone_status_writes_file(tmp_path):
    memory = TeamMemoryFiles(LocalFiles(), tmp_path)
    memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))
    assert (tmp_path / "ledger" / "milestone-status.md").read_bytes() == b"2026-01-01 | A\nStarted"


def test_ask_reports_store_failure(tmp_path):
    (tmp_path / "questions.md").mkdir()
    memory = TeamMemoryFiles(LocalFiles(), tmp_path)
    with pytest.raises(TeamMemoryError, match="Is a directory"):
        memory.ask(QuestionRecord("q2", "2026-01-02", "B", "Second?"))
