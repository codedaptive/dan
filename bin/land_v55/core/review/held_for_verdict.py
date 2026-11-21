# held_for_verdict: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def held_for_verdict(wos: list[str], pending: dict[str, dict], finding: dict) -> bool:
    """A finding on work orders all under Stage 3 review waits silently for the reviewer's verdict, which sends them
    back; a security finding never waits (rule 12, D552): it is raised to the orchestrator at once."""
    return bool(wos) and all(wo in pending for wo in wos) and finding_holds(finding)
