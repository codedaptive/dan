from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The default of interface_timeout_s, the bound landing_blast reads from the team; this read uses the default always.
_TIMEOUT_S = 180


def failing_test_callees(team: Team, folder: Path, path: str, line: int) -> list[tuple[str, int]] | None:
    """The callees, as (file path, start line), that folder's CodeGraph index gives for the function enclosing
    path:line (function_ranges); [] when no function encloses it. None when CodeGraph cannot answer: no symbol map,
    the call fails, exits non-zero or times out, or the answer is not {"definitions": [{"callees": [{"filePath",
    "startLine"}, ...]}, ...]}."""
    symbols = host.function_ranges(team, folder, path)
    if symbols is None:
        return None
    name = next((name for name, first, last in symbols if first <= line <= last), None)
    if name is None:
        return []
    try:
        r = host.subprocess.run([host.CG, "callees", name, "-f", path, "-j", "-p", str(folder)],
                                capture_output=True, text=True, timeout=_TIMEOUT_S)
        definitions = host.json.loads(r.stdout)["definitions"]
        if r.returncode != 0 or not isinstance(definitions, list):
            return None
        return [(callee["filePath"], int(callee["startLine"]))
                for definition in definitions for callee in definition["callees"]]
    except (host.subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError):
        return None

