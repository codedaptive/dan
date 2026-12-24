import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from dan.model.closed_question import ClosedQuestion
from dan.model.decision import Decision
from dan.model.decision_line import DecisionLine
from dan.model.decision_rules import decision_rules
from dan.model.errors import TextError
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_line import QuestionLine
from dan.model.question_record import QuestionRecord
from dan.model.require_repo_handoff import require_repo_handoff
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.files import Files
from dan.timefmt.stamp import Stamp, stamp


class TeamMemoryFiles:
    def __init__(self, files: Files, team: Path, *, now: Callable[[], float] = time.time,
                 central: Path | None = None, team_name: str = "") -> None:
        self._central = central is not None
        self._lines_for_team = DecisionLine(team_name if self._central else None)
        self._files = files
        self._now = now
        self._open = team / "questions.md"
        self._closed = team / "questions-closed.md"
        ledger = central if central is not None else team / "ledger"
        self._current = ledger / "decisions.md"
        self._replaced = ledger / "decisions-replaced.md"
        self._status = (ledger / "milestone-status" / f"{team_name}.md" if self._central
                        else ledger / "milestone-status.md")
        self._handoffs = ledger / "handoffs"

    @contextmanager
    def _locked(self, path: Path) -> Iterator[None]:
        try:
            self._files.ensure_folder(path.parent)
            lock = path.with_suffix(".lock" if path == self._open else ".md.lock")
            token = self._files.lock(lock)
            if token is None:
                raise TeamMemoryError(f"could not lock {lock}")
            try:
                yield
            finally:
                self._files.unlock(token)
        except (OSError, TextError) as error:
            raise TeamMemoryError(str(error)) from error

    def _read(self, path: Path) -> str | None:
        try:
            return self._files.read_text(path) if self._files.exists(path) else None
        except (OSError, TextError) as error:
            raise TeamMemoryError(str(error)) from error

    def _lines(self, path: Path) -> list[str]:
        text = self._read(path)
        if text is None:
            return QuestionLine.HEADER.copy() if path == self._open else []
        return text.splitlines()

    def _used(self, id: str, lines: list[str]) -> bool:
        for source in (lines, self._lines(self._closed)):
            if any(match[1] == id for line in source if (match := QuestionLine.FORM.match(line))):
                return True
        return False

    def used(self, id: str) -> bool:
        return self._used(id, self._lines(self._open))

    def _write_questions(self, lines: list[str]) -> None:
        self._files.write_atomic(self._open, "\n".join(lines).rstrip("\n") + "\n")

    def ask(self, question: QuestionRecord) -> None:
        with self._locked(self._open):
            lines = self._lines(self._open)
            if self._used(question.id, lines):
                raise TeamMemoryError(f"question id {question.id} already used")
            lines.append(QuestionLine.format(question))
            self._write_questions(lines)

    def close(self, id: str, outcome: Literal["answered", "withdrawn"], text: str,
              date: str, who: str) -> None:
        with self._locked(self._open):
            lines = self._lines(self._open)
            for index, line in enumerate(lines):
                question = QuestionLine.parse(line)
                if question is None or question.id != id:
                    continue
                lines.pop(index)
                closed = ClosedQuestion(question, outcome, date, who, text)
                self._files.append(self._closed, QuestionLine.closed(closed) + "\n")
                self._write_questions(lines)
                return
            raise TeamMemoryError(f"question {id} is not open")

    def open_questions(self) -> list[QuestionRecord]:
        return [q for line in self._lines(self._open) if (q := QuestionLine.parse(line))]

    def stray_lines(self) -> list[str]:
        return [line for line in self._lines(self._open)
                if line.startswith("- ") and not QuestionLine.FORM.match(line)]

    def decide(self, decision: Decision) -> None:
        with self._locked(self._current):
            current, archived = self._lines_for_team.update(self._lines(self._current), decision)
            for line in archived:
                self._files.append(self._replaced, line + "\n")
            self._files.write_atomic(self._current, current)

    def decisions(self, words: str = "", replaced: bool = False) -> list[Decision]:
        records = self._lines_for_team.records(self._lines(self._replaced), replaced=True)
        records.extend(self._lines_for_team.records(self._lines(self._current)))
        return decision_rules(records, words, replaced)

    def _handoff_path(self, seat: str) -> Path:
        if Path(seat).name != seat:
            raise TeamMemoryError(f"invalid seat {seat}")
        return self._handoffs / f"{seat}.md"

    def write_handoff(self, handoff: Handoff) -> None:
        require_repo_handoff(self._central)
        path = self._handoff_path(handoff.seat)
        with self._locked(path):
            self._files.write_atomic(path, f"{stamp(self._now(), Stamp.UTC)}\n{handoff.text}")

    def handoff(self, seat: str) -> Handoff | None:
        require_repo_handoff(self._central)
        data = self._read(self._handoff_path(seat))
        if data is None:
            return None
        written_at, _, text = data.partition("\n")
        return Handoff(seat, written_at, text)

    def set_milestone_status(self, status: MilestoneStatus) -> None:
        with self._locked(self._status):
            self._files.write_atomic(self._status, f"{status.date} | {status.who}\n{status.text}")

    def milestone_status(self) -> MilestoneStatus | None:
        data = self._read(self._status)
        if data is None:
            return None
        head, _, text = data.partition("\n")
        date, _, who = head.partition(" | ")
        return MilestoneStatus(date, who, text)
