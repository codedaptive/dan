"""Strict JSON lines for the landing records."""

import json
from pathlib import Path

from dan.ports.files import Files


def read_rows(files: Files, path: Path, *, missing_ok=False) -> list[dict]:
    if missing_ok and not files.exists(path):
        return []
    return [json.loads(line) for line in files.read_text(path).splitlines() if line.strip()]


def append_row(files: Files, path: Path, row: dict) -> None:
    files.append(path, json.dumps(row) + "\n")
