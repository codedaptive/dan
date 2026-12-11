"""docs_queue: the docs queue, <team root>/land/docs-queue.jsonl (SPEC v5.5 §26 step 1). Job rows and done rows are
appended to it and nothing is removed. Standard library only, loaded by path by the landing tool and the v2 loop."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def _path(team_root: Path | str) -> Path:
    return Path(team_root) / "land" / "docs-queue.jsonl"


def _rows(team_root: Path | str) -> list[dict]:
    path = _path(team_root)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _append(team_root: Path | str, row: dict) -> None:
    path = _path(team_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as out:
        out.write(json.dumps(row) + "\n")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def append_docs_job(team_root: Path | str, squash: str, commit: str, requests: list[str], files: list[str]) -> int:
    """Append one job row for a published squash; return its id, one more than the highest job id so far."""
    number = max((row["id"] for row in _rows(team_root) if "id" in row), default=0) + 1
    _append(team_root, {"id": number, "time": _now(), "squash": squash, "commit": commit,
                        "requests": list(requests), "files": list(files)})
    return number


def pending_docs_jobs(team_root: Path | str) -> list[dict]:
    """The job rows whose id is above the highest done id, in file order."""
    rows = _rows(team_root)
    done = max((row["done"] for row in rows if "done" in row), default=0)
    return [row for row in rows if "id" in row and row["id"] > done]


def docs_next(team_root: Path | str) -> dict | None:
    """The next job, None when none is pending: the first pending job and the consecutive ones after it on the same
    set of files, as {"id": the last one's id, "squash": their change ids, "requests": their requests' ordered union,
    "files": their files sorted, "jobs": their rows}."""
    pending = pending_docs_jobs(team_root)
    if not pending:
        return None
    files = set(pending[0]["files"])
    jobs = []
    for row in pending:
        if set(row["files"]) != files:
            break
        jobs.append(row)
    requests = list(dict.fromkeys(name for row in jobs for name in row["requests"]))
    return {"id": jobs[-1]["id"], "squash": [row["squash"] for row in jobs], "requests": requests,
            "files": sorted(files), "jobs": jobs}


def docs_done(team_root: Path | str, number: int) -> None:
    """Mark every job up to and including number done; ValueError when no job has that id, nothing when it is done
    already."""
    rows = _rows(team_root)
    if not any(row.get("id") == number for row in rows):
        raise ValueError(f"no docs job {number}")
    if number <= max((row["done"] for row in rows if "done" in row), default=0):
        return
    _append(team_root, {"done": number, "time": _now()})
