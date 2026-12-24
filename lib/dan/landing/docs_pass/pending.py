import json
from collections.abc import Callable

from dan.landing.docs_pass.assessment import stated_levels, zone_docs
from dan.landing.docs_pass.versions import document_version
from dan.landing.review.records import landed_rec, read_landing_rows
from dan.landing.shared.commands import git, out
from dan.landing.validation.target import ancestry
from dan.landing.shared.tool_made import tool_made
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def landed_stamps(ports: LandingPorts, team: Team) -> list[tuple[str, str]]:
    """(work order, tip) of every landed stamp, the newest landing first."""
    rows = []
    for f in ports.files.glob(team.dir / "wo", "docs-stamp-*.landed.json"):
        try:
            rec = json.loads(ports.files.read_text(f))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and rec.get("tip"):
            rows.append((rec.get("landed_at") or "", f.name[: -len(".landed.json")], rec["tip"]))
    return [(wo, tip) for _, wo, tip in sorted(rows, reverse=True)]


def unpromoted_stamp(ports: LandingPorts, team: Team, h: str, wo: str) -> str | None:
    """An earlier stamp not on base yet: open (cut, in Stage 2 or 4, or sent back), or landed with its tip outside h.
    While there is one, a promotion cuts no stamp, and what it owes stays in docs-pending.jsonl for the first
    promotion that holds that stamp, which then builds on it (Orc-Moot #4267, 2026-11-14: each stamp was cut from
    integration while the one before sat only on landing, so two stamps changed the same version line, and four in one
    morning were sent back at Stage 4, each waiting for a promote, a wo-pull and a hand merge). Landing is one line,
    so the newest landed stamp inside h means every older one is too. This is the v5.4 promotion path; v5.5 stamps
    in the landing (stamp_in_landing)."""
    d = team.dir / "wo"
    for f in sorted(ports.files.glob(d, "docs-stamp-*.json")):
        other = f.name[: -len(".json")]
        if (
            other != wo
            and "." not in other
            and not ports.files.exists(d / f"{other}.landed.json")
            and not ports.files.exists(d / f"{other}.retired.json")
        ):
            return other
    is_anc = ancestry(ports, team)
    for other, tip in landed_stamps(ports, team):
        if other == wo:
            continue
        return None if is_anc(tip, h) else other
    return None


def published_stamps(ports: LandingPorts, team: Team, base: str, h: str) -> list[str]:
    """Tips of the landed stamps that this promotion carries to base (in h, not in base), the newest first."""
    is_anc = ancestry(ports, team)
    tips = []
    for _, tip in landed_stamps(ports, team):
        if is_anc(tip, base):
            break
        if is_anc(tip, h):
            tips.append(tip)
    return tips


def owe_stamps(ports: LandingPorts, team: Team, pend: list[dict], take: list[dict]) -> None:
    """A late row (a stated level with no pending row) joins land/docs-pending.jsonl before the stamp is tried: after
    this promotion it is below base, and collect_stamps never looks there again (moot #3882, 2026-11-11: the stamp
    for 0b6b43755e failed and packages-cognition-deps's level was lost). This is the v5.4 promotion path; v5.5 stamps
    in the landing (stamp_in_landing)."""
    late = [row for row in take if row not in pend]
    if late:
        pend.extend(late)
        ports.files.write_text(team.dir / "docs-pending.jsonl", "".join((json.dumps(row) + "\n" for row in pend)))


def collect_stamps(ports: LandingPorts, team: Team, h: str, base: str, pend: list[dict]) -> list[dict]:
    is_anc = ancestry(ports, team)
    take = [row for row in pend if is_anc(row["hash"], h)]
    seen = {row["wo"] for row in pend}
    stamped = team.dir / "docs-stamped.jsonl"
    if ports.files.exists(stamped):
        seen.update(json.loads(line)["wo"] for line in ports.files.read_text(stamped).splitlines() if line.strip())
    for row in read_landing_rows(team, ports=ports):
        if not stamp_owed(row, seen, base, h, is_anc):
            continue
        rec = landed_rec(team, row["wos"][0], ports=ports) or {}
        if tool_made(rec.get("made_by")):
            continue
        if late := stated_stamp(ports, team, row, rec):
            take.append(late)
    return take


def stamp_owed(row: dict, seen: set[str], base: str, h: str, is_ancestor: Callable[[str, str], bool]) -> bool:
    return bool(
        row.get("hash")
        and row.get("wos")
        and row["wos"][0] not in seen
        and not is_ancestor(row["hash"], base)
        and is_ancestor(row["hash"], h)
    )


def stated_stamp(ports: LandingPorts, team: Team, row: dict, rec: dict) -> dict | None:
    prev = row["range"].split("..")[0]
    docs = stated_stamp_docs(ports, team, row, rec, prev)
    if docs is None:
        return None
    subjects = (
        out(ports, team.repo, "log", "--no-merges", "--format=%s", f"{prev}..{rec['tip']}").splitlines()
        if rec.get("tip")
        else []
    )
    zdocs = zone_docs(ports, team, team.repo, row.get("zone", ""))
    wo = row["wos"][0]
    return {
        "time": row["time"],
        "wo": wo,
        "zone": row.get("zone"),
        "hash": row["hash"],
        "docs": docs,
        "together": zdocs if any(file in docs for file in zdocs) else [],
        "entry": subjects[-1] if subjects else wo,
        "late": True,
    }


def stated_stamp_docs(ports: LandingPorts, team: Team, row: dict, rec: dict, prev: str) -> dict | None:
    per, general = stated_levels(ports, team, prev, rec.get("tip"), rec)
    if not per and not general:
        return None
    docs = dict(per)
    if general:
        for file in out(ports, team.repo, "diff", "--name-only", prev, row["hash"]).splitlines():
            if (
                file.endswith(".md")
                and not file.startswith("docs/_public/")
                and file not in docs
                and document_version(git(ports, team.repo, "show", f"{row['hash']}:{file}", check=False).stdout)
            ):
                docs[file] = general
    return docs
