"""Write one rendered role file with the timing verdict guidance appended."""

from pathlib import Path

from dan.ports.files import Files
from dan.runtime.role_text import TIMING_VERDICTS


def write_role(files: Files, folder: Path, name: str, text: str) -> None:
    files.write_text(folder / f"{name}.md", f"{text}\n{TIMING_VERDICTS}\n")
