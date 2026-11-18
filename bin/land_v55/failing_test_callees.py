from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The default of interface_timeout_s, the bound landing_blast reads from the team; this read uses the default always.
_TIMEOUT_S = 180
# The CLI lists at most 20 callees per definition by default; a function on the failing test's path past that would
# be missed, so the limit is set far above any real function's callee count.
_LIMIT = 10000


def failing_test_callees(team: Team, folder: Path, path: str, line: int) -> list[tuple[str, int]] | None:
    """The callees, as (file path, start line), that the CodeGraph index under the root index_root picks (the CLI's
    `-p`) gives for the innermost function enclosing path:line (function_ranges), over every definition the CLI
    returns; [] when no function encloses it.
    None when CodeGraph cannot answer completely: function_ranges gives None; the call fails, exits non-zero or times
    out; the answer is not JSON; codegraph_complete says it is not whole (at the top level or in any definition:
    "truncated" not exactly false, "total" not an int, or fewer callees than its total; or "definitions" not a list);
    or a callee lacks filePath or has a startLine that int() rejects."""
    ranges = host.function_ranges(team, folder, path, line)
    if not ranges:
        return ranges
    try:
        r = host.subprocess.run([host.CG, "callees", ranges[0][0], "-f", path, "-j", "-l", str(_LIMIT),
                                 "-p", str(host.index_root(team, folder))],
                                capture_output=True, text=True, timeout=_TIMEOUT_S)
        answer = host.json.loads(r.stdout)
        if r.returncode != 0 or not host.codegraph_complete(answer, "callees"):
            return None
        return [(callee["filePath"], int(callee["startLine"]))
                for definition in answer["definitions"] for callee in definition["callees"]]
    except (host.subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError):
        return None
