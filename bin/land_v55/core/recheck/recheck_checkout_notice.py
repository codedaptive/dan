# recheck_checkout_notice: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def recheck_checkout_notice(team: Team, row: dict, result: dict) -> bool:
    """Record a recheck's first failed checkout on the row it is given (the batch's newest) and tell the orchestrator,
    naming every work order of the result's "set"; False when it was told already."""
    with Lock(team):
        rows = read_recheck(team)
        if row not in rows:
            return False
        current = rows[rows.index(row)]
        if "checkout_failed" in current:
            return False
        current["checkout_failed"] = result["time"]
        path = team.dir / "recheck.jsonl"
        temporary = path.with_name(f".{path.name}.tmp")
        temporary.write_text("".join(json.dumps(item) + "\n" for item in rows))
        temporary.replace(path)
    team.notify(team.c("orchestrator", "orc"), "NOTE",
                f"Recheck checkout failed at M {row['M'][:10]} for work orders "
                f"{', '.join(result['set'])}: {' '.join(result['error'].splitlines())}; "
                "the recheck stays pending and is tried again each poll until the checkout works (git's error above "
                "names the cause)" + ("." if team.v55 else "; Stage 6 waits for it."))
    return True
