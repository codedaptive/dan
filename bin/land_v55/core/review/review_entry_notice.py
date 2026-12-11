# review_entry_notice: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def review_entry_notice(team: Team, wo: str) -> str:
    if team.lab:
        return "a lab has no promotion, so no document stamp uses a changelog line: write none (D468)"
    ledger = guard_ledger(team)
    if not ledger:
        return "no guard ledger found"
    if Path(os.path.expanduser(ledger), "changelog", f"{wo}.md").exists():
        # The line is published with the documents, so the team's after step judges it (moot #3980: a line naming
        # `docs/_public` failed `make public-docs` and held every stamp).
        after = (team.cfg.get("docs") or {}).get("after")
        return ("your changelog line is the entry when a promotion stamps its documents"
                + (f"; it is published with them and must pass `{after}`" if after else ""))
    return (f"no changelog/{wo}.md in {ledger}: a promotion that stamps its documents uses "
            "the work order's first commit subject")
