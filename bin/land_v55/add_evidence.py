from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The step each evidence belongs to, named in the refusal.
_STEPS = {"approval": "G6 land", "ccjin-proven": "G8 publish", "g7-passed": "G8 publish",
          "comments-only": "G8 publish", "g7-no-new-failure": "G8 publish", "hotfix-tested": "hotfix publish"}


def add_evidence(team: Team, name: str, commit: str, cfg: Path) -> None:
    """Record evidence `name` on commit through ccwuji, with no detail (SPEC v5.5 §11), for a team whose history is
    ccwuji (its callers check the history, so another history makes no ccwuji call and reads no commit): G6 records
    "approval" on the squash it lands; G8, on integration's tip before it publishes, "comments-only" for a
    comments-only change, else "g7-no-new-failure" when each check that failed in G7 fails on the base too, else, once
    G7 has passed on that tree, "ccjin-proven" on a team that runs ccjin and "g7-passed" on another (each G8 name through
    record_publish_evidence). "hotfix-tested" (hotfix publish) has no recorder yet.
    ccwuji refusing it (a JjError whose answer says exit 3) stops the step, exit 3, naming the step, the evidence, the commit and ccwuji's answer, so nothing
    lands or publishes on a commit whose evidence ccwuji did not take; any other JjError is raised as it is."""
    try:
        host.codeteam_jj.codeteam_ccwuji(["evidence", "add", name, commit], team.repo, config=cfg)
    except host.codeteam_jj.JjError as e:
        # Only Wuji's refusal (its answer's exit 3) is a gate; busy (4) or a git or disk failure (5) is not, and goes
        # out as the JjError it is, so the step can be run again.
        if (getattr(e, "answer", None) or {}).get("exit") != 3:
            raise
        host.die(f"{_STEPS[name]} stopped: ccwuji refused evidence {name} on {commit}: {e}", host.GATE)
