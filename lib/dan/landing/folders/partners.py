from __future__ import annotations

import json
import re
import signal
from pathlib import Path

import dan.landing.folders.sets as folders_sets
from dan.landing.shared.commands import die, git
from dan.model.history import JoinResult
from dan.model.process import Result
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


def not_joined(
    ports: LandingPorts, result: JoinResult, tree: str, bookmark: str, zone_before: str, tip: str
) -> str | None:
    """Return the reason for an explicit non-join or an unverified join, otherwise None."""
    if result.status == "not-joined":
        return "ccwuji answered not-joined"
    if result.status == "joined" and not zone_took_request(ports, tree, bookmark, zone_before, tip):
        return f"{bookmark} stayed at {zone_before}, which does not contain tip {tip}"
    return None


def join_base(ports: LandingPorts, base: str | None) -> dict:
    return {"base": base} if base else {}


def wuji_base(ports: LandingPorts, tree: Path | str) -> str | None:
    """Return the base from Wuji status or warn once and leave the recorded values unchanged."""
    try:
        base = ports.history.codeteam_ccwuji(["status"], tree, actor=None).get("base")
    except ports.history.JjError as error:
        reason = " ".join(str(error).split()) or "ccwuji status failed"
    else:
        if isinstance(base, str) and base.strip():
            return base.strip()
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
        die(ports, f"cannot check squash sources for {branch}: {_failure(objects)}", 1)
    return [line.removesuffix(" commit") for line in objects.text().splitlines() if line.endswith(" commit")]


def _failure(result: Result) -> str:
    reason = result.error_text().strip()
    if reason:
        return reason
    code = result.returncode
    if code < 0:
        name = next((s.name for s in signal.Signals if s == -code), f"signal {-code}")
        ended = f"killed by {name} (exit {code})"
    else:
        ended = f"exit {code}"
    return f"git cat-file {ended}; stdout: {result.text().strip()[-500:] or '(empty)'}"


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
    requests = {member["zone"]: member["wo"] for member in members}
    if not joining:
        words = [member_word(ports, team, word, requests[word]) if word in requests else word for word in partners]
        named = {word.partition("/")[0] for word in words}
        return words + [
            member_word(ports, team, other, wo) for other, wo in requests.items() if other not in named | {zone}
        ]
    words = []
    named = {zone}
    for word in partners:
        partner, _, request = word.partition("/")
        if request or partner not in requests:
            words.append(word)
            named.add(partner)
    for other, wo in requests.items():
        if other not in named:
            word = member_word(ports, team, other, wo)
            words.append(other if own_zone_work(ports, team, zone, word) else word)
    return words


def member_word(ports: LandingPorts, team: Team, zone: str, wo: str) -> str:
    path = team.wo_file(wo)
    if ports.files.exists(path) and open_request(ports, json.loads(ports.files.read_text(path)), zone):
        return f"{zone}/{wo}"
    return zone


def wuji_partner(word: str) -> str:
    """The name ccwuji's --with takes for one of land's partner words (request_partners): Wuji knows a request by its
    workspace name, rwt-<wo>, so ZONE/REQUEST becomes ZONE/rwt-REQUEST; a ZONE word is unchanged."""
    zone, slash, wo = word.partition("/")
    return f"{zone}/rwt-{wo}" if slash else word
