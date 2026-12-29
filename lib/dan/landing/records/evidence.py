from __future__ import annotations

import sys
from collections.abc import Iterable

import dan.landing.publication.followups as publication_followups
from dan.buildq.read_json import read_json
from dan.landing.records.policy_shadow import record_orders
from dan.landing.records.record_integration_result import record_integration_result
from dan.landing.shared.commands import GATE, die, git, out
from dan.landing.shared.remote_timeout import remote_timeout
from dan.landing.shared.timed_out import timed_out
from dan.manifest.landing import jin2
from dan.model.errors import GitError, JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


_STEPS = {"approval": "landing", "ccjin-proven": "publication", "g7-passed": "publication",
          "comments-only": "publication", "g7-no-new-failure": "publication", "hotfix-tested": "hotfix publish"}


def covered_orders(ports: LandingPorts, team: Team, commits: Iterable[str | None]) -> list[str]:
    return sorted({
        order
        for commit in commits if commit
        for order in publication_followups.squash_wos(ports, team.repo, commit) or []
    })


def add_evidence(ports: LandingPorts, team: Team, name: str, commit: str) -> None:
    add_wuji_evidence(ports, team, name, commit)
    if name == "approval":
        approval = read_json(ports.files, team.dir / "approvals" / f"{commit}.json")
        if isinstance(approval, dict) and (zone := approval.get("zone")):
            record_orders(ports, team, zone, name, commit, covered_orders(ports, team, [commit]))


def add_wuji_evidence(ports: LandingPorts, team: Team, name: str, commit: str) -> None:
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
    tip = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    add_evidence(ports, team, name, tip)
    record_integration_result(ports, team, name, "pass", tip)
    orders = covered_orders(ports, team, [member.get("commit") for member in ports.landing_members(rec)])
    record_orders(ports, team, "integration", name, tip, orders)


def wuji_published(ports: LandingPorts, team: Team, rec: dict, what: str) -> str | None:
    """Return the published tip for unfinished bookkeeping, or None if base differs from integration.
    G7's tested tip must match integration.
    A missing or mismatched commit or a different base at origin refuses the finish (exit 3).
    If origin cannot be read, warn and use the local base."""
    base = team.m.get("base", "main")
    main = out(ports, team.repo, "rev-parse", f"refs/heads/{base}")
    integration = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if main != integration:
        return None
    g7 = rec.get("g7_tested")
    if jin2(team.m) and (g7 != integration or "result_ids" not in rec):
        die(ports, f"{what} pass: the proven tip does not match {integration}; nothing published", GATE)
    if g7 != integration:
        die(ports, f"{what} pass: {base} and integration are at {integration[:10]}, "
                 "but the combined integration tests' tested commit is "
                 f"{g7[:10] if g7 else 'not recorded'}: the published commit is not the one the combined integration "
                 "tests passed; nothing published", GATE)
    if (origin := _origin_tip(ports, team, base, what, integration)) is None:
        return integration
    if origin != integration:
        die(ports, f"{what} pass: origin's {base} is at {origin[:10]}, but {base} and integration are at "
                 f"{integration[:10]}: origin never got the publish or moved after it; nothing published", GATE)
    return integration


def _origin_tip(ports: LandingPorts, team: Team, base: str, what: str, integration: str) -> str | None:
    """Origin's tip of base, or None with a warning when it is not read, a read past its deadline included."""
    unread = f"{what}: origin's {base} was not read"
    local = f"the finish goes by the local {base} at {integration[:10]}"
    try:
        r = git(ports, team.repo, "ls-remote", "origin", f"refs/heads/{base}", check=False,
                env={**ports.env, "GIT_TERMINAL_PROMPT": "0"}, timeout=remote_timeout(team))
    except GitError as error:
        if (token := timed_out(error)) is None:
            raise
        print(f"{unread}: ls-remote {token}; {local}", file=sys.stderr)
        return None
    if r.returncode or not r.stdout.strip():
        print(f"{unread}; {local}", file=sys.stderr)
        return None
    return r.stdout.split()[0]
