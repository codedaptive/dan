from pathlib import Path

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.landing.documents.jobs import DocumentationJobs


def docs_review_jobs(verdicts: dict[Path, str]) -> DocumentationJobs:
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    for report, verdict in verdicts.items():
        files.ensure_folder(report.parent)
        files.write_text(report, verdict + "\n")
    return DocumentationJobs(files, clock)
