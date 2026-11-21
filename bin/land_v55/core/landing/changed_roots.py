# changed_roots: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def changed_roots(tree: str | Path, folder: str, files: Iterable[str]) -> list[str]:
    """The packages below an owned folder that hold a file the landing changed: for each changed file under it, the
    outermost folder between the two with a Package.swift, Cargo.toml or pyproject.toml. A file directly in the
    folder, or in no package, adds nothing: the type check covers it. A folder that only holds a tests folder is no
    root here: moot's test command runs packages only, so for scripts/repo_sync Stage 2 asked for a record no command
    could make (Orc-Moot #4528, D527)."""
    d = folder.strip("/")
    if d in ("", ".") or any(c in d for c in "*?["):
        return []
    roots = []
    for f in files:
        if not f.startswith(d + "/"):
            continue
        parts = f[len(d) + 1:].split("/")[:-1]
        for i in range(1, len(parts) + 1):
            candidate = d + "/" + "/".join(parts[:i])
            if any((Path(tree) / candidate / m).is_file() for m in ("Package.swift", "Cargo.toml", "pyproject.toml")):
                roots.append(candidate)
                break
    return list(dict.fromkeys(roots))
