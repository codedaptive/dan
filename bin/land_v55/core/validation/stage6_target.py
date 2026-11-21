# stage6_target: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def stage6_target(team: Team) -> str | None:
    """The commit validation tests next: under [land] v55 the base's tip (each publish moves it, §10); otherwise the
    newest landing commit no pending recheck holds."""
    if team.v55:
        return out(team.repo, "rev-parse", team.m.get("base", "main"))
    # Migration holds this lock through the move record, refs and recheck line; read them as one snapshot.
    with Lock(team):
        T = move_tip(team)
        rows = read_recheck(team)
        commits = out(team.repo, "rev-list", "--first-parent", team.landing).splitlines()
        move = next((row for row in rows if row.get("move") is True), None)
        if T is not None and (move is None or "done" not in move):
            return None
        try:
            return rechecked_commit(commits, [row["M"] for row in rows if "done" not in row], T, ancestry(team),
                                    set_inner_commits(team))
        except PromotionRefused as ex:
            # Undecidable ancestry holds validation; raised, it would end the runner and launchd would loop it.
            print(f"Stage 6 holds: {ex}", file=sys.stderr, flush=True)
            return None
