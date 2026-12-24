from dan.model.decision import Decision
from dan.model.decision_rules import decision_rules
from dan.model.team_memory_error import TeamMemoryError


class DecisionLine:
    def records(self, lines: list[str], replaced: bool = False) -> list[Decision]:
        return [self.parse(line, replaced) for line in lines]

    def update(self, lines: list[str], decision: Decision) -> tuple[str, list[str]]:
        records = [self.parse(line, False) for line in lines]
        ruled = decision_rules(records + [decision], replaced=True)
        archived = {record.subject: record for record in ruled if record.replaced is not None}
        remaining = []
        history = []
        for line, record in zip(lines, records):
            if record.subject in archived:
                history.append(self.format(archived[record.subject]))
            else:
                remaining.append(line)
        remaining.append(self.format(decision))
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
