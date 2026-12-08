from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def record_publish_evidence(team: Team, rec: dict, cfg: Path, g7_passed: bool, comments_only: bool,
                            no_new_failure: bool = False) -> None:
    """G8's evidence on integration's tip, for a team whose history is ccwuji and only with comments_only, g7_passed or
    no_new_failure (otherwise nothing is read and ccwuji is not called): "comments-only" with comments_only or when
    every landing member is labelled no_build, else "g7-no-new-failure" with no_new_failure (each check that failed in
    G7 fails on the base too), else "ccjin-proven" on a team that runs ccjin and "g7-passed" on another (add_evidence:
    refused, exit 3, base unmoved). Evidence names only what was proven (SPEC v5.5 §11): a comment-only landing whose
    first publish failed is retried by `land-verdict pass` with g7_passed, though G7 never ran on it."""
    if not (comments_only or g7_passed or no_new_failure) or host.codeteam_jj.history() != "ccwuji":
        return
    if comments_only or all("no_build" in member for member in host.landing_members(rec)):
        name = "comments-only"
    elif no_new_failure:
        name = "g7-no-new-failure"
    else:
        name = "ccjin-proven" if host.runs_ccjin(team) else "g7-passed"
    host.add_evidence(team, name, host.out(team.repo, "rev-parse", f"refs/heads/{team.integration}"), cfg)
