from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def change_reviewed(team: Team, a) -> None:
    """reviewed under [land] v55: a reviewer after publish (owners) records that it has read the published change
    a.feature (its ID or a unique prefix) as one REVIEWED_FILE row. Nothing waits for the row."""
    me = host.os.environ.get("CODETEAM_SESSION") or host.die("set CODETEAM_SESSION to your session name")
    if me not in host.owners(team):
        host.die(f"{me} is not a reviewer after publish")
    row = host.published_change(team, a.feature) or host.die(f"{a.feature}: not a published change")
    with (team.dir / host.REVIEWED_FILE).open("a") as log:
        log.write(host.json.dumps({"time": host.now(), "change_id": row["change_id"], "by": me}) + "\n")
    print(f"{row['change_id']}: reviewed by {me}")
