from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path

from dan.landing.review.findings import FindingsLock
from dan.landing.shared.commands import die, now, run
from dan.landing.shared.findings import hold_security_findings, security_findings
from dan.paths.old_stored_names import OLD_STORED
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.guard_file import GUARD_FILE
from dan.zone.storage import is_file


def review_fails(ports: LandingPorts, tree: Path) -> list[dict]:
    """The failed reviews in request folder `tree`'s guard file (<git dir>/GUARD_FILE, else the old
    <git dir>/codeteam-test-guards.json, the git dir from `git rev-parse --absolute-git-dir` in the folder): each "reviews" row whose verdict is "FAIL" and whose security
    is not true, as {unit, review, time, findings}, its findings each {where, reason, kind} and those of kind
    "security" left out, since those are held and raised on their own (security_findings). [] when the folder is
    gone, is not a git work tree, or has no guard file or no "reviews". A guard file that cannot be parsed raises, so
    the caller keeps the folder. It reads the file itself, not through the zone tool, because it needs each row's
    verdict, unit and review, which review_findings does not give."""
    if not ports.files.is_dir(tree):
        return []
    r = run(ports, tree, "git", "rev-parse", "--absolute-git-dir", check=False)
    if r.returncode or not r.stdout.strip():
        return []
    git_dir = Path(r.stdout.strip())
    guards = next((git_dir / name for name in (GUARD_FILE, OLD_STORED.test_guards) if is_file(git_dir / name, ports=ports)),
                  None)
    if guards is None:
        return []
    return [{"unit": row.get("unit"), "review": row.get("review"), "time": row.get("time"),
             "findings": [{key: finding.get(key) for key in ("where", "reason", "kind")}
                          for finding in row.get("findings") or [] if finding.get("kind") != "security"]}
            for row in json.loads(ports.files.read_text(guards)).get("reviews", [])
            if row.get("verdict") == "FAIL" and row.get("security") is not True]


@contextmanager
def carry_review_fails(ports: LandingPorts, team: Team, rec: dict, rows: list[dict]) -> Iterator[None]:
    """Carry `rows` (review_fails of request rec's folder) out of the folder while it is removed in the `with` body:
    each is appended as one JSON line {zone, wo, unit, review, findings, time} to <team.dir>/reviews/<zone>.jsonl
    under FindingsLock before the body runs, so the G2 failures outlive the folder (the time is the row's, now() when
    it has none). An OSError on a row's write is one stderr line, and that row is not carried. If the body raises
    (SystemExit from die included), exactly the lines appended here are taken back out under the lock, so a retry
    carries them once, and the exception propagates; a back-out that fails is one stderr line. Nothing is written,
    and no folder made, when `rows` is empty."""
    carried = team.dir / "reviews" / f"{rec['zone']}.jsonl"
    added = []
    for row in rows:
        line = json.dumps({"zone": rec["zone"], "wo": rec["wo"], "unit": row.get("unit"),
                           "review": row.get("review"), "findings": row.get("findings"),
                           "time": row.get("time") or now(ports)})
        try:
            ports.files.ensure_folder(carried.parent)
            with FindingsLock(team, ports=ports):
                ports.files.append(carried, line + "\n")
        except OSError as e:
            print(f"review {row.get('review')} unit {row.get('unit')} ({rec['wo']}) not carried: {e}",
                  file=sys.stderr)
            continue
        added.append(line)
    try:
        yield
    except BaseException:
        if added:
            _back_out(ports, team, carried, added)
        raise


def _back_out(ports: LandingPorts, team: Team, carried: Path, added: list[str]) -> None:
    """Remove one copy of each of `added` from the carried file under FindingsLock; a failure is one stderr line."""
    try:
        with FindingsLock(team, ports=ports):
            lines = ports.files.read_text(carried).splitlines()
            for line in added:
                if line in lines:
                    lines.remove(line)
            ports.files.write_text(carried, "".join(f"{line}\n" for line in lines))
    except Exception as e:      # the removal's own exception is the one that propagates
        print(f"{carried}: review failures of the removal that failed not taken back: {e}", file=sys.stderr)


def read_reviews(ports: LandingPorts, rec: dict, tree: Path) -> tuple[list, list]:
    """Read both kinds before changing the folder or carrying any rows."""
    try:
        return security_findings(ports, tree), review_fails(ports, tree)
    except Exception as e:
        die(ports, f"{rec['wo']}: its review findings cannot be read: {e}; {tree} kept, nothing recorded")


@contextmanager
def hold_reviews(ports: LandingPorts, team: Team, rec: dict, findings: list, fails: list):
    """Roll back both sets of rows if removal fails."""
    hold = hold_security_findings(ports, team, rec, findings) if "joined" in rec else nullcontext()
    with hold as states, carry_review_fails(ports, team, rec, fails):
        yield states
