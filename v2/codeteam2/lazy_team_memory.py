from collections.abc import Callable
from functools import cached_property
from typing import Literal

from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_record import QuestionRecord
from dan.model.retire_outcome import RetireOutcome
from dan.ports.team_memory import TeamMemory


class LazyTeamMemory:
    def __init__(self, build: Callable[[], TeamMemory]) -> None:
        self._build = build

    @cached_property
    def _memory(self) -> TeamMemory:
        return self._build()

    def ask(self, question: QuestionRecord) -> None:
        self._memory.ask(question)

    def close(self, id: str, outcome: Literal["answered", "withdrawn"], text: str,
              date: str, who: str) -> None:
        self._memory.close(id, outcome, text, date, who)

    def open_questions(self) -> list[QuestionRecord]:
        return self._memory.open_questions()

    def used(self, id: str) -> bool:
        return self._memory.used(id)

    def stray_lines(self) -> list[str]:
        return self._memory.stray_lines()

    def write_handoff(self, handoff: Handoff) -> None:
        self._memory.write_handoff(handoff)

    def handoff(self, seat: str) -> Handoff | None:
        return self._memory.handoff(seat)

    def decide(self, decision: Decision) -> list[RetireOutcome]:
        return self._memory.decide(decision)

    def decisions(self, words: str = "", replaced: bool = False) -> list[Decision]:
        return self._memory.decisions(words, replaced)

    def set_milestone_status(self, status: MilestoneStatus) -> list[RetireOutcome]:
        return self._memory.set_milestone_status(status)

    def milestone_status(self) -> MilestoneStatus | None:
        return self._memory.milestone_status()
