from __future__ import annotations

import sys

from dan.landing.shared.commands import GATE, die, git, out
from dan.landing.records.by_hand_g7 import by_hand_complete
from dan.landing.records.g7_failed import g7_failed
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.runtime.mirror_target import mirror_target


# The step each evidence belongs to, named in the refusal.
_STEPS = {"approval": "G6 land", "ccjin-proven": "G8 publish", "g7-passed": "G8 publish",
          "comments-only": "G8 publish", "g7-no-new-failure": "G8 publish", "hotfix-tested": "hotfix publish"}


def add_evidence(ports: LandingPorts, team: Team, name: str, commit: str) -> None:
    """Record evidence `name` on commit through ccwuji, with no detail (SPEC v5.5 §11): G6 records
    "approval" on the squash it lands; G8, on integration's tip before it publishes, "comments-only" for a
    comments-only change, else "g7-no-new-failure" when each check that failed in G7 fails on the base too, else, once
    G7 has passed on that tree, "ccjin-proven" on a team that runs ccjin and "g7-passed" on another (each G8 name through
    record_publish_evidence). "hotfix-tested" (hotfix publish) has no recorder yet.
    ccwuji refusing it (a JjError whose answer says exit 3) stops the step, exit 3, naming the step, the evidence, the commit and ccwuji's answer, so nothing
    lands or publishes on a commit whose evidence ccwuji did not take; any other JjError is raised as it is."""
    try:
        ports.history.wuji.add_evidence(team.repo, name, commit)
    except JjError as e:
        # Only Wuji's refusal (its answer's exit 3) is a gate; busy (4) or a git or disk failure (5) is not, and goes
        # out as the JjError it is, so the step can be run again.
        if (getattr(e, "answer", None) or {}).get("exit") != 3:
            raise
        die(ports, f"{_STEPS[name]} stopped: ccwuji refused evidence {name} on {commit}: {e}", GATE)


def record_publish_evidence(ports: LandingPorts, team: Team, rec: dict, g7_passed: bool, comments_only: bool,
                            no_new_failure: bool = False) -> None:
    """Non-Jin evidence on integration's tip, only with comments_only, g7_passed or no_new_failure (otherwise nothing is
    read and ccwuji is not called): "comments-only" with comments_only or when
    every landing member is labelled no_build, else "g7-no-new-failure" with no_new_failure (each check that failed in
    G7 fails on the base too), else "g7-passed" (add_evidence:
    refused, exit 3, base unmoved). Evidence names only what was proven (SPEC v5.5 §11): a comment-only landing whose
    first publish failed is retried by `land-verdict pass` with g7_passed, though G7 never ran on it."""
    if not (comments_only or g7_passed or no_new_failure):
        return
    if comments_only or all("no_build" in member for member in ports.landing_members(rec)):
        name = "comments-only"
    elif no_new_failure:
        name = "g7-no-new-failure"
    else:
        name = "g7-passed"
    add_evidence(ports, team, name, out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}"))


def wuji_published(ports: LandingPorts, team: Team, rec: dict, what: str) -> str | None:
    """Return the published tip for unfinished bookkeeping, or None if base differs from integration.
    G7's tested tip must match integration, or, on a Jin team whose G7 did not fail, a by-hand-g7 record on integration
    must name the tool fault and the output file.
    A missing or mismatched commit or a different base at the heads remote (mirror_target) refuses the finish (exit 3).
    With no heads remote, use the local base; if it cannot be read, warn and use the local base."""
    base = team.m.get("base", "main")
    main = out(ports, team.repo, "rev-parse", f"refs/heads/{base}")
    integration = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if main != integration:
        return None
    g7 = rec.get("g7_tested")
    unproven = jin2(team.m) and (g7 != integration or "result_ids" not in rec)
    if unproven and not g7_failed(rec) and by_hand_complete(ports, team, integration):
        g7 = integration
    elif unproven:
        die(ports, f"{what} pass: the proven tip does not match {integration}; nothing published", GATE)
    if g7 != integration:
        die(ports, f"{what} pass: {base} and integration are at {integration[:10]}, but G7's tested commit is "
                 f"{g7[:10] if g7 else 'not recorded'}: the published commit is not the one G7 passed; nothing "
                 "published", GATE)
    target = mirror_target(ports, team)
    if not target:
        return integration
    r = git(ports, team.repo, "ls-remote", target, f"refs/heads/{base}", check=False,
                 env={**ports.env, "GIT_TERMINAL_PROMPT": "0"})
    if r.returncode or not r.stdout.strip():
        print(f"{what}: {target}'s {base} was not read; the finish goes by the local {base} at {integration[:10]}",
              file=sys.stderr)
        return integration
    tip = r.stdout.split()[0]
    if tip != integration:
        die(ports, f"{what} pass: {target}'s {base} is at {tip[:10]}, but {base} and integration are at "
                 f"{integration[:10]}: {target} never got the publish or moved after it; nothing published", GATE)
    return integration
