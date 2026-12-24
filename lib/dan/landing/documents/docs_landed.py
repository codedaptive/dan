from __future__ import annotations

from pathlib import Path

_LANDED = "docs-landed.jsonl"


class DocsLanded:
    """The docs seat's landed commits, kept in land/docs-landed.jsonl beside the docs queue (DocumentationJobs)."""

    def docs_landed(self, team_root: Path | str) -> list[dict]:
        """The docs seat's published commits in publish order, each {"id", "time", "commit", "squash", "kind": "docs"
        or "fix", "job"}."""
        return [row for row in self._rows(team_root, _LANDED) if "id" in row]

    def note_docs_land(self, team_root: Path | str, squash: str, job: int | None) -> None:
        """At docs-land: note that squash follows job, the docs-next job id the seat was given and passed as --job;
        nothing is noted when job is None."""
        if job is None:
            return
        self._append(team_root, {"noted": squash, "job": job, "time": self._now()}, _LANDED)

    def record_docs_landed(self, team_root: Path | str, squash: str, commit: str) -> int:
        """Record the docs seat's commit published as squash at commit and return its id. Its job is the one its
        docs-land noted for squash (None when none was), and its kind is "fix" when that job is a review fix job."""
        rows = self._rows(team_root, _LANDED)
        number = next((row["job"] for row in reversed(rows) if row.get("noted") == squash), None)
        job = next((row for row in self._rows(team_root) if number is not None and row.get("id") == number), None)
        landed = max((row["id"] for row in rows if "id" in row), default=0) + 1
        row = {
            "id": landed,
            "time": self._now(),
            "commit": commit,
            "squash": squash,
            "kind": "fix" if job is not None and job.get("kind") == "fix" else "docs",
            "job": number,
        }
        self._append(team_root, row, _LANDED)
        return landed
