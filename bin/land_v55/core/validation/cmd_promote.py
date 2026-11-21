# cmd_promote: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_promote(team: Team, args) -> str:
    """Finish an interrupted promotion, or promote the requested or newest eligible validated landing. Refused under
    [land] v55, where the base moves at publish (G8)."""
    if team.v55:
        die("promote is not used under [land] v55: the base moves at publish (G8)")
    try:
        pending = team.dir / "promote.json"
        if not pending.exists() and v54_unmoved(team):
            die(NOT_MOVED)
        C = json.loads(pending.read_text())["C"] if pending.exists() else args.hash or promotion_target(team)
        if C is None:
            raise PromotionRefused("nothing has passing Stage 6 validation with failures fixed at or before it")
        return stage7(team, C)
    except PromotionRefused as ex:
        die(str(ex))
