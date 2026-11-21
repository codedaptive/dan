# cmd_reviewed: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_reviewed(team, a):
    """Stage 3 reviewers finish work orders; the guard finishes backlogs; feature owners finish rounds. Under [land] v55
    a reviewer after publish records its review of a published change (change_reviewed)."""
    if team.v55:
        return change_reviewed(team, a)
    me = os.environ.get("CODETEAM_SESSION") or die("set CODETEAM_SESSION to your session name")
    p = team.dir / "reviews" / f"{safe(a.feature)}.json"
    row = json.loads(p.read_text()) if p.exists() else {}
    if me == team.c("kong", team.m.get("guard", "Kong")) or (row.get("stage") == 3 and me in row["reviewers"]):
        guard_reviewed(team, a.feature, me)
        return
    if me not in owners(team):
        die(f"{me} is not a feature reviewer")
    with Lock(team):
        fr = load_feature(team, a.feature)
        if not fr["rounds"]:
            die(f"feature {a.feature} has no review round")
        rnd = fr["rounds"][-1]
        rnd["reviewed"][me] = now()
        save_feature(team, fr)
    print(f"feature {a.feature} round {rnd['n']}: reviewed by {me}")
