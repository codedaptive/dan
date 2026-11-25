"""tm_check_run: one run of Temperare's `tm check --json` at a repository's top, for the tool-check command."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# A run with no paths lints the whole tree, which on a big repository takes minutes. The limit stops a hung run;
# the caller treats a timeout as "could not run", never as clean.
TM_TIMEOUT = 1800


def tm_check_run(top: Path, paths: list[str], rules: str, base: str) -> subprocess.CompletedProcess:
    """Run `tm check --json --rules <rules> --base <base> [<path>...]` in top and return the finished process whatever
    its exit code. rules is the rule file's path relative to top; base is a commit, so only findings on lines added
    since it count (tool_check_base); tm reads only the files under the rule file's folder and reports paths relative
    to that folder. Each path is resolved from the current folder and given relative to top; no paths checks the
    whole tree.

    tm is looked up on PATH, then in ~/.local/bin, where the tools live: a step printed for a person to run by hand
    may run under a PATH without it.

    Raises RuntimeError when tm is in neither place (nothing is run; the message names both), when the run times out
    (TM_TIMEOUT seconds) or when it cannot be started (OSError)."""
    local_bin = host.Path.home() / ".local" / "bin"
    tm = host.shutil.which("tm") or host.shutil.which("tm", path=str(local_bin))
    if tm is None:
        raise RuntimeError(f"tm is not on PATH nor in {local_bin}")
    rel = [host.os.path.relpath(host.Path(p).resolve(), top.resolve()) for p in paths]
    try:
        return host.subprocess.run([tm, "check", "--json", "--rules", rules, "--base", base, *rel], cwd=top,
                                   capture_output=True, text=True, timeout=TM_TIMEOUT)
    except (host.subprocess.TimeoutExpired, OSError) as e:
        raise RuntimeError(f"tm check did not finish: {e}") from e
