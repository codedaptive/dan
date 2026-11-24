# partner_tips: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def partner_tips(rec: dict, members: list[dict] | None) -> list[str]:
    """The tips of rec's landing-set partners: every member but rec itself."""
    return [m["tip"] for m in members or [] if m["wo"] != rec["wo"]]
