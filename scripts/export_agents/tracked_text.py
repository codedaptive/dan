"""TrackedText: a string that remembers, for each character, the source line it came from."""
import re
from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class TrackedText:
    text: str
    lines: list[int]

    @classmethod
    def join(cls, parts: list["TrackedText"]) -> "TrackedText":
        """Joins parts with one space; the space takes the line of the part after it."""
        text, lines = "", []
        for part in parts:
            if text:
                text += " "
                lines.append(part.lines[0] if part.lines else lines[-1])
            text += part.text
            lines += part.lines
        return cls(text, lines)

    def line_at(self, index: int) -> int:
        return self.lines[min(index, len(self.lines) - 1)]

    def piece(self, start: int, end: int) -> "TrackedText":
        return TrackedText(self.text[start:end], self.lines[start:end])

    def sub(self, pattern: re.Pattern, repl: str | Callable[[re.Match], str]) -> list[int]:
        """Replaces every match in place; returns the line of each match's first non-space character."""
        text, lines, hits, last = "", [], [], 0
        for match in pattern.finditer(self.text):
            start = match.start()
            new = repl(match) if callable(repl) else match.expand(repl)
            text += self.text[last:start] + new
            lines += self.lines[last:start] + [self.line_at(start)] * len(new)
            hits.append(self.line_at(start + len(match[0]) - len(match[0].lstrip())))
            last = match.end()
        if hits:
            self.text = text + self.text[last:]
            self.lines = lines + self.lines[last:]
        return hits
