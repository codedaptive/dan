"""The two generations of job labels and the information Dan reads from a plist."""
from __future__ import annotations

import plistlib
from dataclasses import dataclass
from pathlib import Path
from xml.parsers.expat import ExpatError

from dan.model.errors import LaunchdError

PREFIX = "com.codeteam"
OLD_PREFIX = "com.bob"
LABELS = tuple(f"{prefix}.codeteam-{runner}" for prefix in (PREFIX, OLD_PREFIX)
               for runner in ("land", "recheck", "validate"))


class InvalidLabel(LaunchdError, ValueError):
    """Callers may distinguish an invalid label from a launchctl failure."""


def old_label(label: str) -> str:
    if not label.startswith(PREFIX + "."):
        raise InvalidLabel(f"{label!r} does not start with {PREFIX + '.'!r}")
    return OLD_PREFIX + label[len(PREFIX):]


@dataclass(frozen=True)
class Job:
    label: str
    arguments: tuple[str, ...]
    run_at_load: bool = False

    @classmethod
    def read(cls, data: bytes):
        try:
            value = plistlib.loads(data)
        except (ValueError, plistlib.InvalidFileException, ExpatError):
            return None
        if not isinstance(value, dict) or not isinstance(value.get("Label"), str):
            return None
        arguments = value.get("ProgramArguments", [])
        if not isinstance(arguments, list):
            return None
        return cls(value["Label"], tuple(map(str, arguments)), bool(value.get("RunAtLoad")))

    def matches(self, prefix: str, program: Path | None) -> bool:
        return self.label.startswith(prefix + ".") and (program is None or str(program) in self.arguments)


def herdr_label(session: str, prefix: str = PREFIX) -> str:
    """Escape underscores too, so the UTF-8 byte encoding is injective."""
    suffix = "".join(chr(b) if b in b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-"
                     else f"_{b:02x}" for b in session.encode())
    return f"{prefix}.codeteam2.herdr.{suffix}"
