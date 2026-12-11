"""queue_docs_job: G8's docs job for a published squash (SPEC v5.5 §26 step 1)."""
from __future__ import annotations

host: object


def queue_docs_job(team: Team, rec: dict, target: str, row: dict, folder: Path) -> None:
    """Append the docs job of rec's squash, published at target, to the team's docs queue, unless the squash is the
    docs seat's own commit (docs_seat_commit). A row with no wos means squash_wos could not read the squash's source
    commits and said so, so the job is queued without that check. The publish has moved base already, so it never
    raises: a failure is one stderr line."""
    try:
        if "wos" in row and host.docs_seat_commit(folder, rec["commit"]):
            return
        host.docs_queue_module().append_docs_job(team.root, rec["change_id"], target, row.get("wos", []),
                                                 rec["changed"])
    except Exception as e:
        print(f"docs job for {rec['change_id']} not queued: {e}", file=host.sys.stderr)
