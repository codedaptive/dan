"""An in-memory docs queue that keeps land's docs_landed contract."""
from pathlib import Path


class DocsQueueStandIn:
    """The docs queue without files: verdicts maps each report path to its verdict."""

    def __init__(self, time: str, verdicts: dict[Path, str]):
        self._time = time
        self._verdicts = verdicts
        self._kinds: dict[int, str] = {}
        self._notes: dict[str, int] = {}
        self._landed: list[dict] = []

    def _add_job(self, kind: str) -> int:
        number = len(self._kinds) + 1
        self._kinds[number] = kind
        return number

    def append_docs_job(self, root: Path | str, squash: str, commit: str, requests: list[str], files: list[str]) -> int:
        """Queue a docs job and return its id."""
        return self._add_job("docs")

    def docs_done(self, root: Path | str, number: int) -> None:
        """Raise ValueError when no job has the id number."""
        if number not in self._kinds:
            raise ValueError(f"no docs job {number}")

    def record_docs_review(self, root: Path | str, commit: str, report: Path | str) -> int | None:
        """Queue a fix job and return its id on FIX, None on GOOD; ValueError on any other verdict."""
        verdict = self._verdicts.get(Path(report), "")
        if verdict not in ("GOOD", "FIX"):
            raise ValueError(f"docs review report {report}: last line {verdict!r} is not GOOD or FIX")
        return self._add_job("fix") if verdict == "FIX" else None

    def note_docs_land(self, root: Path | str, squash: str, job: int | None) -> None:
        """Note that squash follows job; None notes nothing."""
        if job is not None:
            self._notes[squash] = job

    def record_docs_landed(self, root: Path | str, squash: str, commit: str) -> int:
        """Record commit as landed under the job last noted for squash and return the landed id."""
        job = self._notes.get(squash)
        number = len(self._landed) + 1
        self._landed.append({
            "id": number,
            "time": self._time,
            "commit": commit,
            "squash": squash,
            "kind": "fix" if self._kinds.get(job) == "fix" else "docs",
            "job": job,
        })
        return number

    def land_docs(self, root: Path | str, squash: str, commit: str) -> None:
        """Queue a docs job and land commit under it."""
        self.note_docs_land(root, squash, self.append_docs_job(root, squash, commit, [], []))
        self.record_docs_landed(root, squash, commit)

    def land_fix(self, root: Path | str, squash: str, commit: str) -> None:
        """Queue a fix job and land commit under it."""
        self.note_docs_land(root, squash, self._add_job("fix"))
        self.record_docs_landed(root, squash, commit)

    def docs_landed(self, root: Path | str) -> list[dict]:
        """Copies of the landed rows in order."""
        return [dict(row) for row in self._landed]

    def docs_review_on(self, manifest: dict) -> bool:
        """Whether the manifest's [land] docs_review is true."""
        return (manifest.get("land") or {}).get("docs_review") is True
