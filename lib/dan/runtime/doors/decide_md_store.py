from dataclasses import astuple, dataclass
from pathlib import Path

from dan.ports.files import Files

from .decide_entry import DecideEntry

_HEADER = "| date | kind | team | subject | text |\n|---|---|---|---|---|\n"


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

    def entries(self, subject: str) -> list[DecideEntry]:
        if not self.files.exists(self.path):
            return []
        matches = []
        for row in self.files.read_text(self.path).splitlines()[2:]:
            fields = row.removeprefix("| ").removesuffix(" |").split(" | ")
            entry = DecideEntry(*(value.replace(r"\|", "|") for value in fields))
            if entry.subject == subject and entry.kind in ("decided", "decision needed"):
                matches.append(entry)
        return matches
