from collections.abc import Iterable
from typing import Literal

from dan.model.central_questions_error import CENTRAL_QUESTIONS_ERROR
from dan.model.decision import Decision
from dan.model.decision_rules import decision_rules
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_record import QuestionRecord
from dan.model.require_repo_handoff import require_repo_handoff
from dan.model.require_seat import require_seat
from dan.model.retire_outcome import RetireOutcome
from dan.model.team_memory_error import TeamMemoryError


class FakeTeamMemory:
    def __init__(self, *, stray_lines: Iterable[str] = (), central: bool = False,
                 retire_failures: Iterable[RetireOutcome] = ()) -> None:
        self._retire_failures = list(retire_failures)
        self._central = central
        self._stray_lines = [] if central else list(stray_lines)
        self._open: dict[str, QuestionRecord] = {}
        self._closed: dict[str, tuple[QuestionRecord, str, str, str, str]] = {}
        self._handoffs: dict[str, Handoff] = {}
        self._decisions: list[Decision] = []
        self._status: MilestoneStatus | None = None

    def ask(self, question: QuestionRecord) -> None:
        if self._central:
            raise TeamMemoryError(CENTRAL_QUESTIONS_ERROR)
        if self.used(question.id):
            raise TeamMemoryError(f"question id {question.id} already used")
        self._open[question.id] = question

    def close(self, id: str, outcome: Literal["answered", "withdrawn"], text: str,
              date: str, who: str) -> None:
        if self._central:
            raise TeamMemoryError(CENTRAL_QUESTIONS_ERROR)
        if id not in self._open:
            raise TeamMemoryError(f"question {id} is not open")
        self._closed[id] = (self._open.pop(id), outcome, text, date, who)

    def open_questions(self) -> list[QuestionRecord]:
        return list(self._open.values())

    def used(self, id: str) -> bool:
        return id in self._open or id in self._closed

    def stray_lines(self) -> list[str]:
        return self._stray_lines.copy()

    def write_handoff(self, handoff: Handoff) -> None:
        require_repo_handoff(self._central)
        require_seat(handoff.seat)
        self._handoffs[handoff.seat] = handoff

    def handoff(self, seat: str) -> Handoff | None:
        require_repo_handoff(self._central)
        require_seat(seat)
        return self._handoffs.get(seat)

    def decide(self, decision: Decision) -> list[RetireOutcome]:
        decision.check()
        self._decisions.append(decision)
        return self._retire_failures.copy()

    def decisions(self, words: str = "", replaced: bool = False) -> list[Decision]:
        return decision_rules(self._decisions, words, replaced)

    def set_milestone_status(self, status: MilestoneStatus) -> list[RetireOutcome]:
        self._status = status
        return self._retire_failures.copy()

    def milestone_status(self) -> MilestoneStatus | None:
        return self._status
