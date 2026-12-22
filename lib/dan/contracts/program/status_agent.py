#!/usr/bin/env python3
import os
import re
import sys
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path


class StatusAgent:
    def __init__(self, env: Mapping[str, str], report: Callable[[str, str | None], None],
                 echo: Callable[[str], None]) -> None:
        self.folder = Path(env.get("TMPDIR") or tempfile.gettempdir())
        self.seat = env.get("CODETEAM_SESSION") or str(os.getpid())
        self.report = report
        self.echo = echo
        self.pending = bytearray()
        self.number = 0

    def prompt(self, text: str) -> None:
        self.report("working", None)
        self.number += 1
        self.folder.mkdir(exist_ok=True)
        (self.folder / f"{self.seat}-prompt-{self.number}").write_bytes(text.encode("utf-8"))
        self.report("done", None)

    def _message(self, text: str) -> int | None:
        self.echo(text)
        match text.split():
            case ["/exit"]:
                return 0
            case ["exit", code, *_] if re.fullmatch(r"[+-]?\d+", code):
                return int(code)
            case ["blocked", kind, *_]:
                self.report("blocked", kind)
            case [("idle" | "working" | "done" | "error") as state, *_]:
                self.report(state, None)
            case _:
                self.prompt(text)
        return None

    def feed(self, data: bytes) -> int | None:
        for byte in data:
            if byte == 27:
                self.pending.clear()
                self.report("idle", None)
            elif byte == 13:
                code = self._message(self.pending.decode("utf-8"))
                self.pending.clear()
                if code is not None:
                    return code
            else:
                self.pending.append(byte)
        return None


def _report(state: str, kind: str | None = None) -> None:
    fields = [f"state={state}"]
    if kind:
        fields.append(f"kind={kind}")
    fields.append("app=dan-test")
    print("\x1b]7501;" + ":".join(fields) + "\x1b\\", end="", flush=True)


def _main() -> None:
    import termios
    import tty

    fd = sys.stdin.fileno()
    previous = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        attrs = termios.tcgetattr(fd)
        attrs[0] &= ~(termios.ICRNL | termios.INLCR)
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        agent = StatusAgent(os.environ, _report, lambda text: print(text, flush=True))
        print("ready", os.environ.get("DAN_CONTRACT", ""), flush=True)
        if len(sys.argv) > 1:
            agent.prompt(sys.argv[-1])
        while data := os.read(fd, 4096):
            code = agent.feed(data)
            if code is not None:
                sys.exit(code)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


if __name__ == "__main__":
    _main()
