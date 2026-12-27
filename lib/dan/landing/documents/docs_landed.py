from __future__ import annotations

from pathlib import Path

_LANDED = "docs-landed.jsonl"


class DocsLanded:
    """The docs seat's landed commits, kept in land/docs-landed.jsonl beside the docs queue (DocumentationJobs)."""

    def docs_landed(self, team_root: Path | str) -> list[dict]:
        """The docs seat's published commits in publish order, each {"id", "time", "commit", "squash", "kind": "docs"
        or "fix", "job"}."""
        return [row for row in self._rows(team_root, _LANDED) if "id" in row]

    def note_docs_land(self, team_root: Path | str, squash: str, job: int | None, wo: str) -> None:
        """Note at docs-land that request wo's squash follows job, None for a direct follow-up."""
        self._append(team_root, {"noted": squash, "job": job, "wo": wo, "time": self._now()}, _LANDED)

    def docs_folders(self, team_root: Path | str) -> list[dict]:
        """The {"wo", "squash", "commit"} of each request whose newest noted squash landed and whose job is closed."""
        rows = self._rows(team_root, _LANDED)
        done = max((row["done"] for row in self._rows(team_root) if "done" in row), default=0)
        commits = {row["squash"]: row["commit"] for row in rows if "id" in row}
        notes = {row["wo"]: row for row in rows if "wo" in row}
        return [
            {"wo": wo, "squash": note["noted"], "commit": commits[note["noted"]]}
            for wo, note in notes.items()
            if note["noted"] in commits and (note["job"] is None or note["job"] <= done)
        ]

    def record_docs_landed(self, team_root: Path | str, squash: str, commit: str) -> int:
        """Record the docs seat's commit published as squash at commit and return its id. Its job is the one its
        docs-land noted for squash (None when none was), and its kind is "fix" when that job is a review fix job."""
        rows = self._rows(team_root, _LANDED)
        number = next((row["job"] for row in reversed(rows) if row.get("noted") == squash), None)
        job = next((row for row in self._rows(team_root) if number is not None and row.get("id") == number), None)
        landed = max((row["id"] for row in rows if "id" in row), default=0) + 1
        self._append(team_root, {
            "id": landed,
            "time": self._now(),
            "commit": commit,
            "squash": squash,
            "kind": "fix" if job is not None and job.get("kind") == "fix" else "docs",
            "job": number,
        }, _LANDED)
        return landed
