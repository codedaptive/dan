"""cctao_check_run: one run of Tao's `cctao check --json` at a repository's top, for the tool-check command."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cctao_check_run(top: Path, paths: list[str], rules: str, base: str) -> subprocess.CompletedProcess:
    """Run `cctao check --json --rules <rules> --base <base> [<path>...]` in top and return the finished process
    whatever its exit code. rules is the rule file's path relative to top; base is a commit, so only findings on lines
    added since it count (tool_check_base); cctao reads only the files under the rule file's folder and reports paths
    relative to that folder. Each path is resolved from the current folder and given relative to top; no paths checks
    the whole tree.

    cctao is found by share's find_tool: on PATH, then in ~/.local/bin, where the tools live (a step printed for a
    person to run by hand may run under a PATH without it), which is searched only when a home is known.

    Raises RuntimeError when cctao is in neither place (nothing is run; the message names both places), when the run
    times out (CCTAO_TIMEOUT seconds) or when it cannot be started (OSError)."""
    cctao, places = host.find_tool("cctao")
    if cctao is None:
        raise RuntimeError(f"cctao is not on {places[0]} nor in {places[1]}")
    rel = [host.os.path.relpath(host.Path(p).resolve(), top.resolve()) for p in paths]
    try:
        return host.subprocess.run([cctao, "check", "--json", "--rules", rules, "--base", base, *rel], cwd=top,
                                   capture_output=True, text=True, timeout=host.CCTAO_TIMEOUT)
    except (host.subprocess.TimeoutExpired, OSError) as e:
        raise RuntimeError(f"cctao check did not finish: {e}") from e
