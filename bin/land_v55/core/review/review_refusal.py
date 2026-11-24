# review_refusal: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def review_refusal(team: Team, wo: str, reviewer: str) -> str | None:
    """The one line that says why `reviewer` has nothing to record on `wo`, naming the state it is in: landed, sent
    back and not queued again, or a member of a set whose verdict is held; None when it is in none of them."""
    if rec := landed_rec(team, wo):
        return (f"{wo} landed at {rec.get('landed_at') or 'an unrecorded time'}: file the finding against the landed "
                f"work with finding {feature_of(rec)} --wo {wo}")
    p = team.dir / "reviews" / f"{safe(wo)}.json"
    row = json.loads(p.read_text()) if p.exists() else {}
    if row.get("state") == "findings":
        # A row sent back before sent_back was recorded: its file was last written when it went back.
        at = row.get("sent_back") or dt.datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat(
            timespec="seconds")
        return f"{wo} was sent back at {at} and has not been queued again: nothing to record"
    if row.get("with") and reviewer not in row["reviewers"]:
        return (f"{wo} is a member of the set {' + '.join([wo, *(o['wo'] for o in row['with'])])}, "
                "which holds its verdict already")
    return None
