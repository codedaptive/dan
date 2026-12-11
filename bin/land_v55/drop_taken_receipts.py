from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drop_taken_receipts(team: Team, rec: dict) -> None:
    """Drop the held G9 set (held_receipts_file) once base has moved, only when rec's G7 receipts commit took it
    (rec["g7_receipts"]["held"], which commit_g7_receipts writes): a publish with no such commit (a comment-only
    squash published at land-change, a G7 with no steps, or nothing held when G7 committed) leaves the set held for
    the next G7 receipts commit (SPEC-tatertot-stage5 §2 G9, "Where it waits"). Callers hold the landing lock that
    land-verdict pass holds over that commit and the publish."""
    if rec.get("g7_receipts", {}).get("held"):
        host.held_receipts_file(team).unlink(missing_ok=True)
