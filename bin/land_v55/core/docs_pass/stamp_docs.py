# stamp_docs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_docs(team: Team, h: str, base: str) -> str | None:
    """Submit one durable stamp from proven integration, without waiting for checks, review or landing. This is the
    v5.4 promotion path; v5.5 stamps in the landing (stamp_in_landing, history "ccwuji") or at G8 (stamp_after_publish,
    history jj)."""
    if not (team.cfg.get("docs") or {}).get("enabled"):
        return None
    known = stamp_name(team, h)
    pf = team.dir / "docs-pending.jsonl"
    pend = [json.loads(line) for line in pf.read_text().splitlines() if line.strip()] if pf.exists() else []
    if known and resume_stamp(team, known):
        owed = [row for row in pend if ancestry(team)(row["hash"], h)]
        if owed:
            tip = team.wo(known)["branch"] if team.wo_file(known).exists() else f"refs/landed/{known}"
            settle_stamp(team, pend, owed, out(team.repo, "rev-parse", tip))
        return known
    earlier = unpromoted_stamp(team, h, known or "")
    if earlier:
        print(f"Document stamp waits: {earlier} is not on base yet; what this promotion owes is stamped by the first "
              f"promotion that holds it.", file=sys.stderr)
        return None
    base_hash = out(team.repo, "rev-parse", base)
    take = collect_stamps(team, h, base_hash, pend)
    if not take:
        return None
    wo = stamp_name(team, h, new=True)
    owe_stamps(team, pend, take)
    tip = commit_stamp(team, wo, h, take, base_hash)
    settle_stamp(team, pend, take, tip)
    if tip is None:
        return None
    spawn(shlex.join([sys.executable, str(Path(__file__).resolve()), str(team.manifest), "land", wo]))
    return wo
