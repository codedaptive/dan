from __future__ import annotations


def held_receipts_file(team: Team) -> Path:
    """The file under team.dir that holds G9's receipts file set until the next G7 receipts commit takes it
    (SPEC-tatertot-stage5 §2 G9, "Where it waits": outside the integration folder): hold_receipts writes it,
    held_receipts reads it, and a publish drops it once base has moved onto the G7 receipts commit that took it
    (drop_taken_receipts); a refused publish, or one with no such commit, keeps it."""
    return team.dir / "v55-held-receipts.json"
