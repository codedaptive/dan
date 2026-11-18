from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The default of interface_timeout_s, the bound landing_blast reads from the team; this read uses the default always.
_TIMEOUT_S = 180
# The CLI lists at most 20 callees per definition by default; a function on the failing test's path past that would
# be missed, so the limit is set far above any real function's callee count.
_LIMIT = 10000


def failing_test_callees(team: Team, folder: Path, path: str, line: int) -> list[tuple[str, int]] | None:
    """The callees, as (file path, start line), that the CodeGraph index of folder, or of team.repo when folder has
    no .codegraph (the CLI's `-p`; the repo's index is read with the same relative paths), gives for the innermost
    function enclosing path:line (function_ranges), over every definition the CLI returns; [] when no function
    encloses it.
    None when CodeGraph cannot answer completely: function_ranges gives None; the call fails, exits non-zero or times
    out; the answer is not JSON or its definitions is not a list; a definition lacks callees, total or truncated; or a
    definition is truncated or lists fewer callees than its total."""
    ranges = host.function_ranges(team, folder, path, line)
    if not ranges:
        return ranges
    try:
        r = host.subprocess.run([host.CG, "callees", ranges[0][0], "-f", path, "-j", "-l", str(_LIMIT),
                                 "-p", str(_index_root(team, folder))],
                                capture_output=True, text=True, timeout=_TIMEOUT_S)
        definitions = host.json.loads(r.stdout)["definitions"]
        if r.returncode != 0 or not isinstance(definitions, list):
            return None
        if any(d["truncated"] or len(d["callees"]) < d["total"] for d in definitions):
            return None
        return [(callee["filePath"], int(callee["startLine"]))
                for definition in definitions for callee in definition["callees"]]
    except (host.subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError):
        return None


def _index_root(team: Team, folder: Path) -> Path:
    """folder when folder/.codegraph is present (a symlink, broken or not, counts), otherwise team.repo; team is read
    only in the second case. The CLI finds an index only at or above `-p`, so a folder without one is no root."""
    index = folder / ".codegraph"
    return folder if index.is_symlink() or index.exists() else team.repo
