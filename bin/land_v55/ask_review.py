from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ask_review(team: Team, rec: dict, base: str, target: str) -> None:
    """After a publish (SPEC v5.5 §9 step 6, R-36): when [review_after] is enabled, one REQUEST to each reviewer after
    publish (owners) to read the change at target, with the commands to read it, to see what is about to land and to
    file findings on it. The ask is marked fresh, so the loop clears the reviewer's session before delivering it
    (SPEC-tatertot-stage4-2026-11-20 §4.1), and its text is the whole brief. The read command is `git diff <c>^ <c>`
    with c the record's review_commit when it has one (a batch member's own squash commit), else target. Nothing waits
    for the review. The publish has happened, so this never raises (S-29 item 4): any error, the settings and owners
    reads included, is one stderr line and a landed.log row, and a failure to write that row is dropped."""
    change = rec["change_id"]
    try:
        if not host.ra(team)["enabled"]:
            return
        m = f"codeteam-land {team.manifest}"
        rc = rec.get("review_commit", target)
        text = (f"REVIEW {change} | zone {rec['zone']} | on {base} at {target}. Read it: "
                f"git -C {team.repo} diff {rc}^ {rc}; {m} layers --change {change}; {m} findings {change}. "
                f"What is about to land: {m} queue. File each finding: {m} finding {change} --zone {rec['zone']} "
                f"--where <file:line> --severity 1|2|3 --kind <kind> --what <text> [--belongs <where>], or agree with "
                f"one already filed: {m} finding {change} --same-as <fid>. Done: {m} reviewed {change}. Nothing waits for this review.")
        for owner in host.owners(team):
            team.notify(owner, "REQUEST", text, fresh=True)
    except Exception as e:
        print(f"ask for review of {change} not sent: {e}", file=host.sys.stderr)
        try:
            team.log({"time": host.now(), "change_id": change, "result": "review ask not sent", "error": str(e)})
        except Exception:
            pass
