# open_holding_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def open_holding_findings(team: Team, wo: str) -> list[dict]:
    """The open findings on wo that hold it. Findings dropped with finding-drop (judged not real) hold nothing: with no
    finding on the work order still open, it lands as it is (Orc-Tessera #3816, Orc-Aimodel #3813). Nor does a
    security finding (rule 12, D552)."""
    return [f for f in all_findings(team) if wo in f.get("wos", []) and f["state"] == "open" and finding_holds(f)]
