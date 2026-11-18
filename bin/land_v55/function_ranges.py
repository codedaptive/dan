from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The default of interface_timeout_s, the bound landing_blast reads from the team; this read uses the default always.
_TIMEOUT_S = 180
# One symbol line of `codegraph node --symbols-only`: "- `name` (kind) <file> — :<start line>".
_SYMBOL = r"^- `([^`]+)` \(.*:(\d+)\s*$"


def function_ranges(team: Team, folder: Path, path: str) -> list[tuple[str, int, int]] | None:
    """Each symbol of `path` in folder's CodeGraph index as (name, first line, last line), in line order: a symbol
    runs from its start line to the line before the next symbol's start, the last one to the file's end. None when
    CodeGraph cannot answer: the call fails, exits non-zero or times out, the answer has no symbol line, or the file
    cannot be read."""
    try:
        r = host.subprocess.run([host.CG, "node", "-f", path, "--symbols-only", "-p", str(folder)],
                                capture_output=True, text=True, timeout=_TIMEOUT_S)
        end = len((folder / path).read_text().splitlines())
    except (host.subprocess.TimeoutExpired, OSError, UnicodeDecodeError):
        return None
    starts = sorted(((int(line), name) for name, line in host.re.findall(_SYMBOL, r.stdout, host.re.M)))
    if r.returncode != 0 or not starts:
        return None
    lasts = [line - 1 for line, _ in starts[1:]] + [end]
    return [(name, first, last) for (first, name), last in zip(starts, lasts)]
