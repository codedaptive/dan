from __future__ import annotations

host: object


def rebase_touch(tree: str, zone_tip: str) -> list[str] | None:
    """Paths changed or reached by both sides before a move, or None if either side is unknown."""
    try:
        old = host.git_stdout(tree, "merge-base", "HEAD", zone_tip)
        if old == zone_tip:
            return []
        zone = host.git_stdout(tree, "diff", "--name-only", old, zone_tip).splitlines()
        request = [path for path in host.git_stdout(tree, "diff", "--name-only", old, "HEAD").splitlines()
                   if not path.startswith("validation/jin/")]
    except RuntimeError:
        return None
    ting = host.find_tool("ccting")[0]
    if not ting:
        return None
    left = _reach(ting, tree, zone)
    right = _reach(ting, tree, request)
    if left is None or right is None:
        return None
    return sorted(left & right)


def _reach(ting: str, tree: str, files: list[str]) -> set[str] | None:
    if not files:
        return set()
    try:
        run = host.subprocess.run([ting, "affected", "-j", "-p", tree, *files],
                                  cwd=tree, capture_output=True, text=True)
        answer = host.json.loads(run.stdout)
    except (OSError, ValueError):
        return None
    if run.returncode or not isinstance(answer, dict) or not isinstance(answer.get("affectedTests"), list):
        return None
    reasons = (answer.get("completeness") or {}).get("reasons") or []
    if any(isinstance(reason, dict) and reason.get("kind") in ("incomplete-index", "unresolved") for reason in reasons):
        return None
    paths = set(files)
    for entry in answer["affectedTests"]:
        if isinstance(entry, dict):
            entry = entry.get("file") or entry.get("path")
        if not isinstance(entry, str):
            return None
        paths.add(entry)
    return paths
