from __future__ import annotations

import sys
from collections.abc import Callable

from dan.model.question_record import QuestionRecord

from .resources import Resources

LIMITS = {"problem": 400, "option": 200, "pick": 200}
_ACCESS = {
    "list": "read",
    "check": "read",
    "ask": "read-write",
    "answered": "read-write",
    "withdraw": "read-write",
}


class Question(Resources):
    LIMITS = LIMITS

    def require_access(self, verb: str, check: Callable[..., str | None]) -> None:
        refusal = check("repo", "questions", _ACCESS[verb])
        if refusal is not None:
            self.die(f"{verb} refused: {refusal}")

    def ask_line(self, a, today: str, me: str) -> QuestionRecord:
        text = self.one_line(a.problem, "problem")
        if a.option:
            if not text.endswith("?"):
                self.die("the problem ends with the question itself, and a question mark")
            text += " | Options: " + "; ".join(
                f"({chr(97 + n)}) {self.one_line(o, 'option')}" for n, o in enumerate(a.option)
            )
        if a.pick is not None:
            text += f" | Recommend: {self.one_line(a.pick, 'pick')}"
        if a.detail:
            text += f" | Detail: {' '.join(a.detail.split())}"
        return QuestionRecord(a.id, today, me, text)

    def die(self, msg):
        print(f"codeteam-question: {msg}", file=self.ports.stderr())
        sys.exit(2)

    def one_line(self, text, what):
        t = " ".join(str(text).split())
        if not t:
            self.die(f"{what} is empty")
        if "|" in t:
            self.die(f"{what} must not contain '|'")
        if len(t) > self.LIMITS[what]:
            self.die(
                f"{what} is {len(t)} characters; the limit is {self.LIMITS[what]}. Put the detail in a report and name it with --detail"
            )
        return t
