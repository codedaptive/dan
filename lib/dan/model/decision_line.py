from pathlib import Path

from dan.model.decision import Decision
from dan.model.decision_rules import decision_rules
from dan.model.team_memory_error import TeamMemoryError


class DecisionLine:
    def __init__(self, team: str | None = None) -> None:
        if team is not None and (Path(team).name != team or team in (".", "..") or "|" in team
                                 or team.splitlines() != [team]):
            raise TeamMemoryError(f"invalid central team {team!r}")
        self._prefix = "" if team is None else f"- {team} | "

    def _record(self, line: str, replaced: bool) -> Decision | None:
        if not self._prefix:
            return self.parse(line, replaced)
        if not line.startswith(self._prefix):
            return None
        return self.parse("- " + line.removeprefix(self._prefix), replaced)

    def _line(self, record: Decision) -> str:
        line = self.format(record)
        if not self._prefix:
            return line
        if line.splitlines() != [line]:
            raise TeamMemoryError("central decision must fit on one line")
        return self._prefix + line.removeprefix("- ")

    def records(self, lines: list[str], replaced: bool = False) -> list[Decision]:
        return [record for line in lines if (record := self._record(line, replaced)) is not None]

    def update(self, lines: list[str], decision: Decision) -> tuple[str, list[str]]:
        records = [self._record(line, False) for line in lines]
        current = [record for record in records if record is not None]
        ruled = decision_rules(current + [decision], replaced=True)
        archived = {record.subject: record for record in ruled if record.replaced is not None}
        remaining = []
        history = []
        for line, record in zip(lines, records):
            if record is not None and record.subject in archived:
                history.append(self._line(archived[record.subject]))
            else:
                remaining.append(line)
        remaining.append(self._line(decision))
        return "\n".join(remaining) + "\n", history

    @staticmethod
    def format(record: Decision) -> str:
        line = f"- {record.subject} | {record.date} | {record.who} | {record.text}"
        if record.replaced is not None:
            line += f" | replaced {record.replaced}"
        return line

    @staticmethod
    def parse(line: str, replaced: bool) -> Decision:
        fields = line.removeprefix("- ").split(" | ", 3)
        if not line.startswith("- ") or len(fields) != 4:
            raise TeamMemoryError(f"invalid decision: {line}")
        subject, date, who, text = fields
        if not replaced:
            return Decision(subject, date, who, text)
        text, separator, replacement = text.rpartition(" | replaced ")
        if not separator:
            raise TeamMemoryError(f"missing replacement date: {line}")
        return Decision(subject, date, who, text, replacement)
