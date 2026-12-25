import re

# Bookkeeping, never a gate. After landing, record pending document levels and report missing file references in added
# Markdown; promotion stamps versions, dates and changelog entries in a docs-only work order. The zone's SPEC and
# INTERFACE move together; public API removals or changes imply MAJOR, and additions imply MINOR.

FRONT_VERSION = re.compile(r"^version:\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", re.M)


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
