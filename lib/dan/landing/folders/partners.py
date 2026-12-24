from __future__ import annotations

import inspect
import json
import re
from pathlib import Path

import dan.landing.folders.sets as folders_sets
from dan.landing.shared.commands import die, git
from dan.model.history import JoinResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_took_request(ports: LandingPorts, tree: str, bookmark: str, zone_before: str, tip: str) -> bool:
    """A joined answer stands if the zone moved or already contains the pre-join request tip."""
    after = git(ports, tree, "rev-parse", bookmark).stdout.strip()
    return (
        after != zone_before
        or tip == after
        or git(ports, tree, "merge-base", "--is-ancestor", tip, after, check=False).returncode == 0
    )


def not_joined(ports: LandingPorts, result: JoinResult, tree: str, bookmark: str, zone_before: str, tip: str) -> bool:
    """Honor an explicit non-join and verify a reported join against the locked zone and request tip."""
    return result.status == "not-joined" or (
        result.status == "joined" and not zone_took_request(ports, tree, bookmark, zone_before, tip)
    )


def join_base(ports: LandingPorts, base: str | None) -> dict:
    """The base= keyword for codeteam_jj.join when it takes one (shared's no-own-commits check) and base is known;
    else no keyword, so the join behaves as before shared's change."""
    if not base:
        return {}
    try:
        takes = "base" in inspect.signature(ports.history.join).parameters
    except (TypeError, ValueError):
        return {}
    return {"base": base} if takes else {}


def wuji_base(ports: LandingPorts, tree: Path | str, *, settled: bool = False) -> str | None:
    """Return the base from Wuji status or warn once and leave the recorded values unchanged.
    With settled, a paused replay has no usable base."""
    try:
        answer = ports.history.codeteam_ccwuji(["status"], tree, actor=None)
    except ports.history.JjError as error:
        reason = " ".join(str(error).split()) or "ccwuji status failed"
    else:
        base = answer.get("base")
        if settled and answer.get("outcome") == "paused":
            reason = "ccwuji status reports a paused replay"
        elif isinstance(base, str) and base.strip():
            return base.strip()
        else:
            reason = "ccwuji status returned no base"
    ports.emit(f"{tree}: base not recorded: {reason}", file=ports.stderr())
    return None


def own_zone_work(ports: LandingPorts, team: Team, zone: str, word: str) -> list[str]:
    """Partner-side request saves of zone outside its current history and its published squash sources."""
    fields = (
        "%H%x00%(trailers:key=Wuji-Zone,valueonly,separator=%x1f)"
        "%x00%(trailers:key=Wuji-Request,valueonly,separator=%x1f)"
    )
    branch = f"refs/heads/zone/{zone}"
    log = git(
        ports,
        team.repo,
        "log",
        f"--format={fields}",
        folders_sets.partner_side(ports, team, word),
        "--not",
        branch,
        *_squash_sources(ports, team.repo, branch),
        "--",
    )
    commits = []
    for row in log.stdout.splitlines():
        commit, zones, requests = row.split("\x00")
        if requests and zone in zones.split("\x1f"):
            commits.append(commit)
    return commits


def _squash_sources(ports: LandingPorts, repo: Path, branch: str) -> list[str]:
    """Keep only squash tips still available as commits, even after Git has pruned old history."""
    history = git(ports, repo, "log", "--format=%(trailers:key=Wuji-Squash-Of,valueonly)", branch, "--")
    tips = {line for line in history.stdout.splitlines() if re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", line)}
    if not tips:
        return []
    objects = ports.proc.run(
        ["git", "cat-file", "--batch-check=%(objectname) %(objecttype)"],
        cwd=repo,
        stdin=("\n".join(sorted(tips)) + "\n").encode(),
    )
    if objects.returncode:
        die(ports, f"cannot check squash sources for {branch}: {objects.error_text().strip()}", 1)
    return [line.removesuffix(" commit") for line in objects.text().splitlines() if line.endswith(" commit")]


def open_request(ports: LandingPorts, record: dict, zone: str) -> bool:
    """An unjoined request of this zone with its folder still present."""
    return (
        record.get("zone") == zone
        and "joined" not in record
        and bool(record.get("tree"))
        and ports.files.is_dir(Path(record["tree"]))
    )


def set_partners(
    ports: LandingPorts, team: Team, zone: str, members: list[dict], partners: list[str], *, joining: bool
) -> list[str]:
    """Resolve given member zones at cut; at join add every other member in landing order. A member whose open
    request's side holds this zone's own work joins as its zone's tip, never absent (SPEC v5.5 §17 step 3)."""
    requests = {member["zone"]: member["wo"] for member in members}
    if not joining:
        return [
            _member_word(ports, team, other, requests[other]) if (other := word.partition("/")[0]) in requests else word
            for word in partners
        ]
    words = [word for word in partners if word.partition("/")[0] not in requests]
    for other, wo in requests.items():
        if other != zone:
            word = _member_word(ports, team, other, wo)
            words.append(other if own_zone_work(ports, team, zone, word) else word)
    return words


def _member_word(ports: LandingPorts, team: Team, zone: str, wo: str) -> str:
    path = team.wo_file(wo)
    if ports.files.exists(path) and open_request(ports, json.loads(ports.files.read_text(path)), zone):
        return f"{zone}/{wo}"
    return zone


def wuji_partner(word: str) -> str:
    """The name ccwuji's --with takes for one of land's partner words (request_partners): Wuji knows a request by its
    workspace name, rwt-<wo>, so ZONE/REQUEST becomes ZONE/rwt-REQUEST; a ZONE word is unchanged."""
    zone, slash, wo = word.partition("/")
    return f"{zone}/rwt-{wo}" if slash else word
