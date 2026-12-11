# cmd_promote: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_promote(team: Team, args) -> str:
    """Finish a leftover promote.json, or promote the requested (resolved by commit_of to its full commit) or newest
    eligible validated landing. A HASH commit_of reads no commit from (a bare @ among them) is refused before
    anything reaches stage7. A leftover is refused, its file kept, when HASH names a different commit from its C,
    and when its replay is refused. Refused under [land] v55, where the base moves at publish (G8)."""
    if team.v55:
        die("promote is not used under [land] v55: the base moves at publish (G8)")

    def commit(x: str) -> str:
        from codeteam_commit_of import commit_of
        return commit_of(team.repo, x)

    def requested() -> str:
        return commit(args.hash) or die(f"{args.hash} is not a commit")

    try:
        pending = team.dir / "promote.json"
        if not pending.exists():
            if v54_unmoved(team):
                die(NOT_MOVED)
            C = requested() if args.hash else promotion_target(team)
            if C is None:
                raise PromotionRefused("nothing has passing Stage 6 validation with failures fixed at or before it")
            return stage7(team, C)
        record = json.loads(pending.read_text())
        if args.hash is not None:
            if requested() != commit(record["C"]):
                raise leftover_promotion(pending, record, requested=args.hash)
        return stage7(team, record["C"])
    except PromotionRefused as ex:
        die(str(ex))
