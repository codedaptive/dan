"""read_role: one catalog role, read once for every build step that needs it."""
from pathlib import Path

from export_agents.front_matter import front_matter


def read_role(catalog: Path, role: str, fixforward: bool) -> dict:
    """Returns the role's catalog-relative path, front matter (meta, lines), body and body line, its base role (a -fold
    role counts as its base), its kind, and its agent names: (try, "<role>-<try>") for a `ladder: N` role, else
    [(0, role)]. With fixforward, roles/<role>-fixforward.md is read when it exists."""
    path = f"roles/{role}-fixforward.md"
    if not (fixforward and (Path(catalog) / path).is_file()):
        path = f"roles/{role}.md"
    meta, lines, body, body_line = front_matter((Path(catalog) / path).read_text())
    ladder = int(meta.get("ladder", 0) or 0)
    return {"role": role, "base": role.removesuffix("-fold"), "path": path, "meta": meta, "lines": lines,
            "body": body, "body_line": body_line, "kind": meta["kind"],
            "names": [(i, f"{role}-{i}") for i in range(1, ladder + 1)] if ladder else [(0, role)]}
