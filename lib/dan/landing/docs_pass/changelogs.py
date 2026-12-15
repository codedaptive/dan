import os
import re
from pathlib import Path

from dan.landing.docs_pass.citations import PublicDocs, public_docs
from dan.landing.docs_pass.versions import document_version, set_front_matter
from dan.landing.review.verdicts import guard_ledger, ledger_entry
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.ports import local_time


def changelog_path(doc):
    """A document's changelog file: beside it, <STEM>_CHANGELOG.md, one for a zone's SPEC and INTERFACE together.
    Append-only and merged by union (UNION_LOGS), so entries from two sides never clash."""
    d, b = os.path.split(doc)
    return os.path.join(d, re.sub(r"(_SPEC|_INTERFACE)?\.md$", "", b, flags=re.I) + "_CHANGELOG.md")


def section_heads(text):
    """(line index, line) of each `## ` heading outside fenced code blocks (``` or ~~~, closed by a run of the same
    character at least as long), in order."""
    heads, fence = [], None
    for i, line in enumerate(text.splitlines(keepends=True)):
        s = line.lstrip(" ")
        if fence:
            if s.rstrip().startswith(fence) and not s.rstrip().strip(fence[0]):
                fence = None
            continue
        m = re.match(r"(`{3,}|~{3,})", s)
        if m:
            fence = m.group(1)
        elif line.startswith("## "):
            heads.append((i, line))
    return heads


def take_changelog_section(text):
    """(the document without its `## Changelog` section, that section's body or ''). The section is the last
    `## Changelog` heading outside fenced code blocks, up to the next such `## ` heading (moot #3890: VERSIONING.md's
    example heading inside a code block was taken, and the text after it went with it)."""
    heads = section_heads(text)
    found = [i for i, line in heads if line.startswith("## Changelog") and line.endswith("\n")]
    if not found:
        return text, ""
    lines = text.splitlines(keepends=True)
    start = found[-1]
    nxt = next((i for i, _ in heads if i > start), None)
    end = nxt if nxt is not None else len(lines)
    before = "".join(lines[:start]).rstrip("\n") + "\n"
    return before + ("\n" + "".join(lines[end:]) if nxt is not None else ""), "".join(lines[start + 1 : end]).strip()


def stamp_entry(ports: LandingPorts, ledger: str | None, row: dict, docs: PublicDocs | None) -> str:
    path = ledger_entry(ports, ledger, row["wo"])
    if path:
        text = ports.files.read_text(path).strip()
    else:
        text = docs.cite(row["entry"]) if docs else row["entry"]
    return text if text.startswith("- ") else f"- {row['wo']}: {text}"


def write_stamp_changelogs(ports: LandingPorts, team: Team, tree: Path, logs: dict) -> None:
    today = local_time(ports.clock).date().isoformat()
    ledger = guard_ledger(team, ports=ports)
    docs = public_docs(ports, tree)
    for file, log in logs.items():
        path = tree / file
        text = (
            ports.files.read_text(path)
            if ports.files.exists(path)
            else f"# {path.name[: -len('_CHANGELOG.md')]} changelog\n\n"
            "Append-only: newest at the end. Written at each promotion; never edited by hand.\n"
        )
        for doc, section in log["moved"]:
            text = text.rstrip("\n") + f"\n\n## Earlier entries, moved from {Path(doc).name} on {today}\n\n{section}\n"
        rows = sorted(log["wos"], key=lambda row: row["time"])
        text = (
            text.rstrip("\n")
            + f"\n\n## {'.'.join(map(str, log['version']))} -- {today}\n\n"
            + "\n".join(stamp_entry(ports, ledger, row, docs) for row in rows)
            + "\n"
        )
        ports.files.write_text(path, text)


def write_stamp_documents(ports: LandingPorts, tree: Path, take: list[dict], targets: dict) -> dict:
    logs = {}
    today = local_time(ports.clock).date().isoformat()
    for file, version in sorted(targets.items()):
        text = ports.files.read_text(tree / file)
        if version != document_version(text):
            text = set_front_matter(text, version, today)
        text, section = take_changelog_section(text)
        ports.files.write_text(tree / file, text)
        log = logs.setdefault(changelog_path(file), {"moved": [], "version": version, "wos": []})
        log["version"] = max(log["version"], version)
        if section:
            log["moved"].append((file, section))
        for row in take:
            if file in row["docs"] and row not in log["wos"]:
                log["wos"].append(row)
    return logs
