import re
from dataclasses import dataclass

from dan.hooks.words.shell_keywords import KEYWORDS
from dan.hooks.words.shell_reader import ShellReader


_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_COMMAND_LEADS = KEYWORDS | {"!", "{"}


def _glued(char: str) -> bool:
    return not char.isspace() and char not in ";&|<>()`"


@dataclass
class _Scope:
    opening: int
    word_start: int
    assignment_position: bool = True
    has_pipe: bool = False
    has_nested: bool = False
    word_has_group: bool = False

    def separate(self, text: str, i: int) -> None:
        if text[i] in ";&|":
            self.has_pipe |= text[i] == "|"
            self.assignment_position = True
        elif not text[i].isspace():
            self.assignment_position = False
        elif self.word_start < i and not _ASSIGNMENT.match(text, self.word_start, i) \
                and text[self.word_start:i] not in _COMMAND_LEADS:
            self.assignment_position = False
        self.word_start = i + 1
        self.word_has_group = False

    def is_glob(self, text: str, end: int, parent: "_Scope") -> bool:
        before, after = text[self.opening - 1], text[end + 1]
        if before in "$<>":
            return False
        if parent.assignment_position and _ASSIGNMENT.fullmatch(text, parent.word_start, self.opening):
            return False
        if before == ")" or after == "(" or _glued(after):
            return True
        holds_glob = self.has_pipe or self.has_nested
        if _glued(before):
            return holds_glob or parent.word_has_group
        return holds_glob and not parent.assignment_position


def glob_group(line: str) -> bool:
    masked = " " + ShellReader.PIECE.sub(".", ShellReader.lines(line)) + " "
    stack = [_Scope(-1, 0)]
    for i, char in enumerate(masked):
        if char == "(":
            stack.append(_Scope(i, i + 1))
        elif char == ")" and len(stack) > 1:
            group = stack.pop()
            if group.is_glob(masked, i, stack[-1]):
                return True
            stack[-1].has_nested = True
            stack[-1].word_has_group = True
        elif not _glued(char):
            stack[-1].separate(masked, i)
    return False
