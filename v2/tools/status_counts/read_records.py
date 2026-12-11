"""The JSON objects of a .jsonl transcript, in file order; lines that are not a JSON object are skipped."""
from collections.abc import Iterator
import json
from pathlib import Path


def read_records(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                yield record
