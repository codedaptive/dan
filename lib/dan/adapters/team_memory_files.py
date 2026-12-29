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
from dan.model.handoff_path import handoff_path
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_line import QuestionLine
from dan.model.question_record import QuestionRecord
from dan.model.retire_outcome import RetireOutcome
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.files import Files
from dan.timefmt.stamp import Stamp, stamp
from dan.timefmt.utc import utc_epoch


class TeamMemoryFiles:
    def __init__(self, files: Files, team: Path, *, now: Callable[[], float] = time.time) -> None:
        self._decision_lines = DecisionLine()
        self._files = files
        self._now = now
        self._open = team / "questions.md"
        self._closed = team / "questions-closed.md"
        ledger = team / "ledger"
        self._current = ledger / "decisions.md"
        self._replaced = ledger / "decisions-replaced.md"
        self._status = ledger / "milestone-status.md"
        self._ledger = ledger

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

    def decide(self, decision: Decision) -> list[RetireOutcome]:
        decision.check()
        with self._locked(self._current):
            current, archived = self._decision_lines.update(self._lines(self._current), decision)
            for line in archived:
                self._files.append(self._replaced, line + "\n")
            self._files.write_atomic(self._current, current)
        return []

    def decisions(self, words: str = "", replaced: bool = False) -> list[Decision]:
        records = self._decision_lines.records(self._lines(self._replaced), replaced=True)
        records.extend(self._decision_lines.records(self._lines(self._current)))
        return decision_rules(records, words, replaced)

    def _check_spelling(self, path: Path) -> bool:
        if not self._files.exists(path):
            return False
        names = self._files.list_folder(path.parent)
        if path.name in names:
            return True
        for name in names:
            if name.casefold() == path.name.casefold() and self._files.same_file(path.parent / name, path):
                raise TeamMemoryError(f"seat {path.stem} differs only in case from seat {Path(name).stem}: "
                                      "both name one handoff file")
        return False

    def write_handoff(self, handoff: Handoff) -> None:
        path = handoff_path(self._ledger, handoff.seat)
        with self._locked(path):
            self._check_spelling(path)
            self._files.write_atomic(path, f"{stamp(self._now(), Stamp.UTC)}\n{handoff.text}")

    def handoff(self, seat: str) -> Handoff | None:
        path = handoff_path(self._ledger, seat)
        try:
            if not self._check_spelling(path):
                return None
            data = self._files.read_text(path)
        except (OSError, TextError) as error:
            raise TeamMemoryError(str(error)) from error
        first, _, text = data.partition("\n")
        epoch = utc_epoch(first)
        if epoch is None or stamp(epoch, Stamp.UTC) != first:
            raise TeamMemoryError(f"{path}: first line is not the UTC time YYYY-MM-DDTHH:MM:SSZ")
        return Handoff(seat, first, text)

    def set_milestone_status(self, status: MilestoneStatus) -> list[RetireOutcome]:
        with self._locked(self._status):
            self._files.write_atomic(self._status, f"{status.date} | {status.who}\n{status.text}")
        return []

    def milestone_status(self) -> MilestoneStatus | None:
        data = self._read(self._status)
        if data is None:
            return None
        head, _, text = data.partition("\n")
        date, _, who = head.partition(" | ")
        return MilestoneStatus(date, who, text)
