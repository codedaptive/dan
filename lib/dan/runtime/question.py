from __future__ import annotations

import sys

from dan.paths.program_name import program_name

from .resources import Resources

LIMITS = {"problem": 400, "option": 200, "pick": 200}


class Question(Resources):
    LIMITS = LIMITS

    def ask_line(self, a, today: str, me: str) -> str:
        line = f"- {a.id} | {today} {me or 'Bob'} | {self.one_line(a.problem, 'problem')}"
        if a.option:
            if not line.endswith("?"):
                self.die("the problem ends with the question itself, and a question mark")
            line += " | Options: " + "; ".join(
                f"({chr(97 + n)}) {self.one_line(o, 'option')}" for n, o in enumerate(a.option)
            )
        if a.pick is not None:
            line += f" | Recommend: {self.one_line(a.pick, 'pick')}"
        if a.detail:
            line += f" | Detail: {' '.join(a.detail.split())}"
        return line

    def die(self, msg):
        print(f"{program_name('codeteam-question')}: {msg}", file=self.ports.stderr())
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
