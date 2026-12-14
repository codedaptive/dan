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


def _next_id(team_root: Path | str) -> int:
    return max((row["id"] for row in _rows(team_root) if "id" in row), default=0) + 1


def append_docs_job(team_root: Path | str, squash: str, commit: str, requests: list[str], files: list[str]) -> int:
    """Append one job row for a published squash; return its id, one more than the highest job id so far."""
    number = _next_id(team_root)
    _append(team_root, {"id": number, "time": _now(), "squash": squash, "commit": commit,
                        "requests": list(requests), "files": list(files)})
    return number


def pending_docs_jobs(team_root: Path | str) -> list[dict]:
    """The job rows whose id is above the highest done id, in file order."""
    rows = _rows(team_root)
    done = max((row["done"] for row in rows if "done" in row), default=0)
    return [row for row in rows if "id" in row and row["id"] > done]


def docs_next(team_root: Path | str) -> dict | None:
    """The next job, None when none is pending. A pending review fix comes alone, as {"id", "kind": "fix", "commit",
    "report", "squash": [], "requests": [], "files": [], "jobs": [its row]}. Otherwise the first pending job and the
    consecutive ones after it on the same set of files, up to the next fix, as {"id": the last one's id, "squash":
    their change ids, "requests": their requests' ordered union, "files": their files sorted, "jobs": their rows}."""
    pending = pending_docs_jobs(team_root)
    if not pending:
        return None
    first = pending[0]
    if first.get("kind") == "fix":
        return {"id": first["id"], "kind": "fix", "commit": first["commit"], "report": first["report"],
                "squash": [], "requests": [], "files": [], "jobs": [first]}
    files = set(first["files"])
    jobs = []
    for row in pending:
        if row.get("kind") == "fix" or set(row["files"]) != files:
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


def docs_review_on(manifest: dict) -> bool:
    """Whether the manifest's [land] docs_review is true."""
    return (manifest.get("land") or {}).get("docs_review") is True


def record_docs_review(team_root: Path | str, commit: str, report: Path | str) -> int | None:
    """Record the review of commit whose report's last non-blank line is its verdict, GOOD or FIX (ValueError
    otherwise), in land/docs-review.jsonl. On FIX also queue a fix job and return its id; on GOOD return None."""
    lines = [line.strip() for line in Path(report).read_text().splitlines() if line.strip()]
    verdict = lines[-1] if lines else ""
    if verdict not in ("GOOD", "FIX"):
        raise ValueError(f"docs review report {report}: last line {verdict!r} is not GOOD or FIX")
    reviews = Path(team_root) / "land" / "docs-review.jsonl"
    reviews.parent.mkdir(parents=True, exist_ok=True)
    with reviews.open("a") as out:
        out.write(json.dumps({"commit": commit, "verdict": verdict, "report": str(report), "time": _now()}) + "\n")
    if verdict == "GOOD":
        return None
    number = _next_id(team_root)
    _append(team_root, {"id": number, "time": _now(), "kind": "fix", "commit": commit, "report": str(report)})
    return number
