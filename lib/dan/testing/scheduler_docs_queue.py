"""Stage docs and fix landings on a caller-supplied queue."""
from pathlib import Path
from typing import Protocol

from dan.ports.landing import LandingDocs
from dan.ports.scheduler import DocsQueue


class _Queue(LandingDocs, DocsQueue, Protocol):
    pass


class DocsQueueStandIn:
    def __init__(self, queue: _Queue) -> None:
        self._jobs = queue
        self.append_docs_job = self._jobs.append_docs_job
        self.pending_docs_jobs = self._jobs.pending_docs_jobs
        self.docs_next = self._jobs.docs_next
        self.docs_done = self._jobs.docs_done
        self.record_docs_review = self._jobs.record_docs_review
        self.note_docs_land = self._jobs.note_docs_land
        self.record_docs_landed = self._jobs.record_docs_landed
        self.docs_folders = self._jobs.docs_folders
        self.docs_landed = self._jobs.docs_landed
        self.docs_review_on = self._jobs.docs_review_on

    def land_docs(self, root: Path | str, squash: str, commit: str) -> None:
        """Queue a docs job and land commit under it."""
        self.note_docs_land(root, squash, self.append_docs_job(root, squash, commit, [], []), squash)
        self.record_docs_landed(root, squash, commit)

    def land_fix(self, root: Path | str, squash: str, commit: str, reviewed: str, report: Path | str) -> None:
        """Queue the review's fix job and land commit under it."""
        self.note_docs_land(root, squash, self._jobs.record_docs_review(root, reviewed, report), squash)
        self.record_docs_landed(root, squash, commit)
