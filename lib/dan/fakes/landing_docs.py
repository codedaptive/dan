from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path


def _highest(rows: list[dict], key: str) -> int:
    return max((row[key] for row in rows if key in row), default=0)


@dataclass
class MemoryLandingDocs:
    queue: dict[Path, list[dict]] = field(default_factory=lambda: defaultdict(list))
    landed: dict[Path, list[dict]] = field(default_factory=lambda: defaultdict(list))

    def append_docs_job(self, team_root: Path, squash: str, commit: str, requests: list[str], files: list[str]) -> int:
        rows = self.queue[team_root]
        number = _highest(rows, "id") + 1
        rows.append({
            "id": number, "squash": squash, "commit": commit, "requests": list(requests), "files": list(files),
        })
        return number

    def docs_done(self, team_root: Path, number: int) -> None:
        rows = self.queue[team_root]
        if not any(row.get("id") == number for row in rows):
            raise ValueError(f"no docs job {number}")
        if number > _highest(rows, "done"):
            rows.append({"done": number})

    def note_docs_land(self, team_root: Path, squash: str, job: int | None, wo: str) -> None:
        self.landed[team_root].append({"noted": squash, "job": job, "wo": wo})

    def record_docs_landed(self, team_root: Path, squash: str, commit: str) -> int:
        rows = self.landed[team_root]
        landed = _highest(rows, "id") + 1
        rows.append({"id": landed, "commit": commit, "squash": squash})
        return landed

    def docs_folders(self, team_root: Path) -> list[dict]:
        rows = self.landed[team_root]
        done = _highest(self.queue[team_root], "done")
        commits = {row["squash"]: row["commit"] for row in rows if "id" in row}
        notes = {row["wo"]: row for row in rows if "wo" in row}
        return [
            {"wo": wo, "squash": note["noted"], "commit": commits[note["noted"]]}
            for wo, note in notes.items()
            if note["noted"] in commits and (note["job"] is None or note["job"] <= done)
        ]
