import re

# Bookkeeping, never a gate. After landing, record pending document levels and report missing file references in added
# Markdown; promotion stamps versions, dates and changelog entries in a docs-only work order. The zone's SPEC and
# INTERFACE move together; public API removals or changes imply MAJOR, and additions imply MINOR.

FRONT_VERSION = re.compile(r"^version:\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", re.M)
EXTERNAL_MARK = "<!-- external -->"  # on a Markdown line: its file names are not this repository's (moot #3901)


def missing_file_refs(lines, tracked, names, removed=()):
    """File names on these added Markdown lines that name no tracked file. A name also on one of the removed lines was
    there before the landing, so it is not one the landing added (spec v5.1: file references added to Markdown are
    checked; moot #4205, 2026-11-13: rewording a commit id on an old changelog line re-raised a file that moved after
    the entry was written). A line with EXTERNAL_MARK is skipped: it cites another repository's files or a package's
    own file list (moot #3901, 2026-11-12: FactExtractionKit's SPEC named ai-model-lab files and a finder package's
    contents, and each NOTE cost a lane turn)."""
    had = {ref for line in removed for ref in FILE_REF.findall(line)}
    broken = []
    for line in lines:
        if EXTERNAL_MARK in line.lower():
            continue
        for ref in FILE_REF.findall(line):
            if (
                ref in had
                or ref in tracked
                or (("/" not in ref) and ref in names)
                or any(t_.endswith("/" + ref) for t_ in tracked)
            ):
                continue
            broken.append(ref)
    return broken


FILE_REF = re.compile(
    r"(?<![\w/.+-])((?:[\w.+-]+/)*[\w.+-]+\.(?:swift|rs|py|ts|js|md|toml|json|ya?ml|sh|c|h|m|mm|sql))(?![\w-])(?::\d+(?:-\d+)?)?"
)
# A plus sign is part of a name: Type+Extension.swift is the house name for an extension file (Orc-Moot #4292, D469).
# (?![\w-]) after the extension: `AuditGate.contentID` is not a file AuditGate.c, nor `Substrate.mutate` Substrate.m,
# nor `[package.metadata.moot-test]` package.metadata.m (moot #12584: every zone documenting Swift API was told so).


LEVELS = ("patch", "minor", "major")


def document_version(text):
    if not text.startswith("---"):
        return None
    head = text.split("\n---", 1)[0]
    m = FRONT_VERSION.search(head)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def bump_version(v, level):
    return (v[0] + 1, 0, 0) if level == "major" else (v[0], v[1] + 1, 0) if level == "minor" else (v[0], v[1], v[2] + 1)


def set_front_matter(text, ver, date):
    head, rest = text.split("\n---", 1)
    head = re.sub(r"^version:.*$", f"version: {'.'.join(map(str, ver))}", head, count=1, flags=re.M)
    head = (
        re.sub(r"^date:.*$", f"date: {date}", head, count=1, flags=re.M)
        if re.search(r"^date:", head, re.M)
        else head + f"\ndate: {date}"
    )
    return head + "\n---" + rest


DOC_LEVEL = re.compile(r"^Doc-Level:[ \t]*(?:(\S+)[ \t]+)?(major|minor|patch)[ \t]*$", re.M | re.I)
