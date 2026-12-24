from dataclasses import astuple, dataclass
from pathlib import Path

from dan.ports.files import Files

from .decide_entry import DecideEntry

_HEADER = "| date | kind | team | subject | text |\n|---|---|---|---|---|\n"


def _fields(row: str) -> list[str]:
    return row.removeprefix("| ").removesuffix(" |").split(" | ")


@dataclass
class MdDecideStore:
    files: Files
    path: Path

    def file(self, entry: DecideEntry) -> bool:
        self.files.ensure_folder(self.path.parent)
        header = "" if self.files.exists(self.path) else _HEADER
        fields = (value.replace("|", r"\|").replace("\n", " ") for value in astuple(entry))
        self.files.append(self.path, header + "| " + " | ".join(fields) + " |\n")
        return True

    def _rows(self) -> list[DecideEntry]:
        if not self.files.exists(self.path):
            return []
        rows = self.files.read_text(self.path).splitlines()[2:]
        return [DecideEntry(*(value.replace(r"\|", "|") for value in _fields(row))) for row in rows]

    def entries(self, subject: str) -> list[DecideEntry]:
        return [
            entry for entry in self._rows()
            if entry.subject == subject and entry.kind in ("decided", "decision needed")
        ]

    def milestone(self, product: str) -> DecideEntry | None:
        matches = [entry for entry in self._rows() if entry.kind == "milestone status" and entry.subject == product]
        return matches[-1] if matches else None
