import re
from dataclasses import dataclass, field

from dan.hooks.zone_guard.mentioned_docs import mentioned_docs

_NUMBER = re.compile(r"(?:[0-9]+|\$)(?:[ \t]*~[ \t]*[0-9]+)?")
_RELATIVE = re.compile(r"[+~][ \t]*[0-9]+")


@dataclass
class _Script:
    text: str
    pos: int = 0
    targets: list[str] = field(default_factory=list)
    executes: bool = False
    commands: list[str] = field(default_factory=list)

    def take(self):
        if self.pos >= len(self.text):
            raise ValueError
        self.pos += 1
        return self.text[self.pos - 1]

    def skip(self, chars):
        while self.pos < len(self.text) and self.text[self.pos] in chars:
            self.pos += 1

    def delimited(self, delimiter):
        if delimiter == "\n":
            raise ValueError
        while (char := self.take()) != delimiter:
            if char == "\\":
                self.take()
            elif char == "\n":
                raise ValueError

    def address(self, second=False):
        if match := _NUMBER.match(self.text, self.pos):
            self.pos = match.end()
        elif second and (match := _RELATIVE.match(self.text, self.pos)):
            self.pos = match.end()
        elif self.text.startswith(("/", "\\"), self.pos):
            self.delimited("/" if self.take() == "/" else self.take())
            self.skip("IM")
        else:
            return False
        self.skip(" \t")
        return True

    def line(self, continued=False):
        start = self.pos
        while self.pos < len(self.text) and self.text[self.pos] != "\n":
            if self.take() == "\\" and continued and self.pos < len(self.text):
                self.take()
        return self.text[start:self.pos].lstrip()

    def substitution_flags(self):
        start = self.pos
        self.skip("0123456789gpiImMe \t")
        if "e" in self.text[start:self.pos]:
            self.executes = True
        if self.text.startswith("w", self.pos):
            self.pos += 1
            self.targets.append(self.line())
        elif self.pos < len(self.text) and self.text[self.pos] not in ";\n}":
            raise ValueError

    def command(self, op):
        if op in "{}=dDgGhHnNpPxzF":
            return
        if op in "sy":
            delimiter = self.take()
            self.delimited(delimiter)
            self.delimited(delimiter)
            if op == "s":
                self.substitution_flags()
        elif op in "wW":
            self.targets.append(self.line())
        elif op == "e":
            if shell := self.line():
                self.commands.append(shell)
                self.targets.extend(mentioned_docs(shell))
            else:
                self.executes = True
        else:
            self.non_writer(op)

    def non_writer(self, op):
        if op in "rR#aic":
            self.line(continued=op in "aic")
        elif op in ":btTv":
            self.skip(" \t")
            start = self.pos
            while self.pos < len(self.text) and self.text[self.pos] not in ";\n}":
                self.pos += 1
            if re.search(r"\s", self.text[start:self.pos].rstrip(" \t")):
                raise ValueError
        elif op in "qQlL":
            self.skip(" \t0123456789")
        else:
            raise ValueError


def sed_script_targets(text: str) -> tuple[list[str], bool, list[str]] | None:
    """Collect named outputs, pattern-space execution and shell commands, or None for unreadable grammar."""
    script = _Script(text)
    try:
        while script.pos < len(text):
            script.skip(" \t\r\f\v\n;")
            if script.pos == len(text):
                break
            if script.address() and text.startswith(",", script.pos):
                script.pos += 1
                script.skip(" \t")
                if not script.address(second=True):
                    return None
            if text.startswith("!", script.pos):
                script.pos += 1
                script.skip(" \t")
            script.command(script.take())
    except ValueError:
        return None
    return script.targets, script.executes, script.commands
