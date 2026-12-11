"""spec_doc: whether a finding's place is a spec or rule document (spec v5.5 §9 step 7)."""
import posixpath


def spec_doc(where: str) -> bool:
    """Whether the path of where (<path>:<line>, the part before the first ':'), with its '.' and '..' parts
    resolved, is a .md under docs/design/ or rules/: a finding there stays its own fix-forward for the file's owner,
    never joins a batched order."""
    path = posixpath.normpath(where.split(":", 1)[0])
    return path.startswith(("docs/design/", "rules/")) and path.endswith(".md")
