from pathlib import Path

from dan.landing.docs_pass.versions import LEVELS, bump_version, document_version
from dan.landing.landing.workspace import team_env
from dan.landing.review.verdicts import guard_ledger
from dan.landing.shared.commands import command_text, git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def stamp_levels(take: list[dict]) -> tuple[dict, set[tuple]]:
    levels, groups = {}, set()
    for row in take:
        for file, level in row["docs"].items():
            if level != "hand":
                levels[file] = max(levels.get(file) or level, level, key=LEVELS.index)
            # A file only hand rows touched stays None; a level row replaces None, whichever row comes first.
            levels.setdefault(file, None)
        if len(row.get("together") or []) > 1:
            groups.add(tuple(sorted(row["together"])))
    return levels, groups


def document_targets(
    ports: LandingPorts, team: Team, tree: Path, levels: dict, base: str, stamps: list[str] = ()
) -> dict:
    """Each document's version: its owed level applied once to the newest version already published, at the last
    promotion (base) or by a stamp this promotion carries to base (stamps); a version at or past that is kept (set by
    hand). A stamp's own bump is no hand-set version: the rows owed now were not in what it published (Orc-Moot #4267,
    2026-11-14: CorpusKit's patch, owed after the stamp that published 11.2.0, read 11.1.0 as its base, left the
    document at 11.2.0 and wrote a second 11.2.0 heading)."""
    targets = {}
    for file, level in levels.items():
        path = tree / file
        current = document_version(ports.files.read_text(path)) if ports.files.exists(path) else None
        if not current:
            continue
        published = [
            v
            for v in (
                document_version(git(ports, team.repo, "show", f"{ref}:{file}", check=False).stdout)
                for ref in (base, *stamps)
            )
            if v
        ]
        before = max(published) if published else None
        targets[file] = max(current, bump_version(before, level)) if before and level else current
    return targets


def align_doc_targets(ports: LandingPorts, tree: Path, targets: dict, groups: set[tuple]) -> None:
    for group in groups:
        versions = {
            file: document_version(ports.files.read_text(tree / file))
            for file in group
            if ports.files.exists(tree / file)
        }
        top = max(
            [targets.get(file) or version for file, version in versions.items() if version] or [None], default=None
        )
        for file, version in versions.items():
            if version and top:
                targets[file] = top


def stamp_sources(ports: LandingPorts, team: Team, logs: dict) -> str:
    """Where each line a stamp adds to a changelog comes from, for the note when the after step refuses one. The text
    a refusal quotes was written by someone else: moot #3980, 2026-11-12, a line naming `docs/_public` came from
    Kong's changelog entry file, which no record the orchestrator searched held, and every later stamp would fail on
    it."""
    ledger = guard_ledger(team, ports=ports)
    parts = []
    for file, log in sorted(logs.items()):
        src = []
        for row in sorted(log["wos"], key=lambda row: row["time"]):
            path = Path(ports.files.expanduser(ledger), "changelog", f"{row['wo']}.md") if ledger else None
            src.append(f"{row['wo']} ({path if path and ports.files.exists(path) else 'its first commit subject'})")
        src += [f"the changelog section moved from {doc}" for doc, _ in log["moved"]]
        if src:
            parts.append(f"{file} takes {', '.join(src)}")
    return (
        "Its entries: " + "; ".join(parts) + ". " if parts else ""
    ) + "Reword the one the refusal names; the next promotion stamps the owed documents again."


def stamp_step_output(done) -> str:
    text = ((done.stdout or "") + (done.stderr or "")).strip()
    return text[-1500:] if len(text) > 1500 else text


def run_after(ports: LandingPorts, team, tree, logs, stage):
    """Stage generated changelogs before the docs hook reads tracked files."""
    after = (team.cfg.get("docs") or {}).get("after")
    if after:
        stage()
        done = command_text(ports, ["/bin/sh", "-c", after], cwd=tree, env=team_env(ports, team))
        if done.returncode:
            raise StampFailed(
                f"[land.docs] after `{after}` exited {done.returncode}:\n{stamp_step_output(done)}\n"
                f"{stamp_sources(ports, team, logs)}"
            )


class StampFailed(Exception):
    """Why a stamp could not be committed, for the orchestrator's note."""
