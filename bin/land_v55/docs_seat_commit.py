"""docs_seat_commit: whether a published squash is the docs seat's own commit (SPEC v5.5 §26 step 1)."""
from __future__ import annotations

host: object


def docs_seat_commit(folder: Path, commit: str) -> bool:
    """True when every commit of the squash's S^1..source range has a subject starting `docs: follow squash `. It
    runs after the publish, so it never raises: False with one stderr line when the commits cannot be read."""
    try:
        parents, message = host.commit_header(folder, commit)
        source = host.squash_source(parents, message)
        log = host.codeteam_jj._git(["log", "--format=%s", f"{parents[0]}..{source}"], folder).stdout
    except Exception as e:
        print(f"docs seat check of {commit[:12]} not read: {e}", file=host.sys.stderr)
        return False
    subjects = log.splitlines()
    return bool(subjects) and all(subject.startswith("docs: follow squash ") for subject in subjects)
