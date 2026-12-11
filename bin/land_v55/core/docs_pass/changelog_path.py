# changelog_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def changelog_path(doc):
    """A document's changelog file: beside it, <STEM>_CHANGELOG.md, one for a zone's SPEC and INTERFACE together.
    Append-only and merged by union (UNION_LOGS), so entries from two sides never clash."""
    d, b = os.path.split(doc)
    return os.path.join(d, re.sub(r"(_SPEC|_INTERFACE)?\.md$", "", b, flags=re.I) + "_CHANGELOG.md")
