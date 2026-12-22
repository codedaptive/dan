from dan.model.decision import Decision
from dan.model.team_memory_error import TeamMemoryError


class DecisionLine:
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
