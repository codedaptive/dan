from __future__ import annotations

import json
from pathlib import Path

from dan.buildq.runner.hkey import hkey
from dan.buildq.runner.median import median


class History:
    """Q/../queue-history.jsonl, read at most once after each change."""

    def __init__(self, files, path: Path):
        self.path = path
        self.files = files
        self.rows: dict[str, list[dict]] | None = None

    def recent(self, key: str) -> list[dict]:
        if self.rows is None:
            self.rows = {}
            try:
                lines = self.files.read_text(self.path).splitlines()
            except OSError:
                lines = []
            for line in lines:
                try:
                    row = json.loads(line)
                    float(row["cpu_seconds"]), float(row["wall_seconds"])
                    self.rows.setdefault(row["hkey"], []).append(row)
                except (ValueError, KeyError, TypeError):
                    continue
        return self.rows.get(key, [])[-5:]

    def median_wall(self, key: str) -> float | None:
        rows = self.recent(key)
        return median(max(r["wall_seconds"], 1) for r in rows) if rows else None

    def append(self, job: dict, record: dict, now: float) -> None:
        cpu, wall = record.get("cpu_seconds"), record.get("seconds")
        if not isinstance(cpu, (int, float)) or not isinstance(wall, (int, float)):
            return
        row = {"hkey": hkey(job), "class": job["class"], "cpu_seconds": cpu, "wall_seconds": wall, "finished": now}
        self.files.append(self.path, json.dumps(row) + "\n")
        self.rows = None
