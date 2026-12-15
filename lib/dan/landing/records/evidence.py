from __future__ import annotations

import json
import sys
from pathlib import Path

from dan.manifest.reader import runs_ccjin
from dan.landing.landing.workspace import team_env
from dan.landing.shared.commands import GATE, die, git, out
from dan.manifest.landing import jin2
from dan.model.errors import JjError
from dan.model.files import record_text
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def ccjin_proven(ports: LandingPorts, team: Team, commit: str, folder: Path) -> dict:
    """The G6 or G8 entry for commit (SPEC-tatertot-stage5 §2 G6, G8, §5.4): `ccjin proven <commit> --json` run in
    folder with the team's integration env, as {"commit", "exit": ccjin's exit code, "checks": [{"check": its id,
    "kind", "level", "verdict", "receipt"}, ...]}. An answer that is not a JSON object with a checks list gives
    {"commit", "exit", "error": one line naming the answer} instead, as does ccjin not being found (exit None). The
    landing or publish that asks goes on whatever the entry says, so this never refuses."""
    ccjin, places = ports.find_tool("ccjin")
    if ccjin is None:
        return {"commit": commit, "exit": None, "error": f"ccjin is not on {places[0]} nor in {places[1]}"}
    run = ports.receipts.capture(str(folder), ["proven", commit, "--json"], env=team_env(ports, team, "integration"),
                         stdin=None)
    output = record_text(run.stdout, "strict")
    try:
        answer = json.loads(output)
    except ValueError:
        answer = None
    if not isinstance(answer, dict) or not isinstance(answer.get("checks"), list):
        said = " ".join((output.strip() or record_text(run.stderr, "strict").strip()).split())[:300]
        return {"commit": commit, "exit": run.returncode, "error": f"ccjin proven {commit} --json answered: {said}"}
    return {"commit": commit, "exit": run.returncode,
            "checks": [{"check": check.get("id"), "kind": check.get("kind"), "level": check.get("level"),
                        "verdict": check.get("verdict"), "receipt": check.get("receipt")}
                       for check in answer["checks"]]}


def integration_proven(ports: LandingPorts, team: Team, rec: dict, folder: Path) -> None:
    """G8 (SPEC-tatertot-stage5 §2 G8, §5.4): on a team that runs ccjin, set rec["g8"], unless rec already has one, to
    ccjin_proven's answer for the commit integration is at now, read from its branch before G8's second read of the
    review and the publish move base there (a G7 receipts commit made after the landing sits on it, so the record's
    position is not that commit). Any other team: rec is left as it is and ccjin is not called."""
    if "g8" in rec or not runs_ccjin(team):
        return
    rec["g8"] = ccjin_proven(ports, team, out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}"), folder)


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
    """G8's evidence on integration's tip, only with comments_only, g7_passed or no_new_failure (otherwise nothing is
    read and ccwuji is not called): "comments-only" with comments_only or when
    every landing member is labelled no_build, else "g7-no-new-failure" with no_new_failure (each check that failed in
    G7 fails on the base too), else "ccjin-proven" on a team that runs ccjin and "g7-passed" on another (add_evidence:
    refused, exit 3, base unmoved). Evidence names only what was proven (SPEC v5.5 §11): a comment-only landing whose
    first publish failed is retried by `land-verdict pass` with g7_passed, though G7 never ran on it."""
    if not (comments_only or g7_passed or no_new_failure):
        return
    if comments_only or all("no_build" in member for member in ports.landing_members(rec)):
        name = "comments-only"
    elif no_new_failure:
        name = "g7-no-new-failure"
    else:
        name = "ccjin-proven" if runs_ccjin(team) else "g7-passed"
    add_evidence(ports, team, name, out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}"))


def wuji_published(ports: LandingPorts, team: Team, rec: dict, what: str) -> str | None:
    """Return the published tip for unfinished bookkeeping, or None if base differs from integration.
    G7's receipts commit, or the tested tip when there was no receipts commit, must match integration.
    A missing or mismatched commit or a different base at origin refuses the finish (exit 3).
    If origin cannot be read, warn and use the local base."""
    base = team.m.get("base", "main")
    main = out(ports, team.repo, "rev-parse", f"refs/heads/{base}")
    integration = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if main != integration:
        return None
    g7 = rec.get("g7_tested")
    if not jin2(team.m):
        g7 = rec.get("g7_receipts", {}).get("commit") or g7
    elif g7 != integration or "result_ids" not in rec:
        die(ports, f"{what} pass: the proven tip does not match {integration}; nothing published", GATE)
    if g7 != integration:
        die(ports, f"{what} pass: {base} and integration are at {integration[:10]}, but G7's receipts commit is "
                 f"{g7[:10] if g7 else 'not recorded'}: the published commit is not the one G7 passed; nothing "
                 "published", GATE)
    r = git(ports, team.repo, "ls-remote", "origin", f"refs/heads/{base}", check=False,
                 env={**ports.env, "GIT_TERMINAL_PROMPT": "0"})
    if r.returncode or not r.stdout.strip():
        print(f"{what}: origin's {base} was not read; the finish goes by the local {base} at {integration[:10]}",
              file=sys.stderr)
        return integration
    origin = r.stdout.split()[0]
    if origin != integration:
        die(ports, f"{what} pass: origin's {base} is at {origin[:10]}, but {base} and integration are at "
                 f"{integration[:10]}: origin never got the publish or moved after it; nothing published", GATE)
    return integration
