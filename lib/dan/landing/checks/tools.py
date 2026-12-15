"""cctao_check_run: one run of Tao's `cctao check --json` at a repository's top, for the tool-check command."""

from __future__ import annotations

import json
import posixpath
from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.landing_review import TextResult


def cctao_check_run(ports: LandingPorts, top: Path, paths: list[str], rules: str, base: str) -> TextResult:
    """Run `cctao check --json --rules <rules> --base <base> [<path>...]` in top and return the finished process
    whatever its exit code. rules is the rule file's path relative to top; base is a commit, so only findings on lines
    added since it count (tool_check_base); cctao reads only the files under the rule file's folder and reports paths
    relative to that folder. Each path is resolved from the current folder and given relative to top; no paths checks
    the whole tree.

    cctao is found by share's find_tool: on PATH, then in ~/.local/bin, where the tools live (a step printed for a
    person to run by hand may run under a PATH without it), which is searched only when a home is known.

    Raises RuntimeError when cctao is in neither place (nothing is run; the message names both places), or when the
    run cannot be started (OSError)."""
    cctao, places = ports.find_tool("cctao")
    if cctao is None:
        raise RuntimeError(f"cctao is not on {places[0]} nor in {places[1]}")
    rel = [posixpath.relpath(ports.files.resolve(Path(p)), ports.files.resolve(top)) for p in paths]
    try:
        return ports.run_tool([cctao, "check", "--json", "--rules", rules, "--base", base, *rel], cwd=top)
    except OSError as e:
        raise RuntimeError(f"cctao check did not finish: {e}") from e


def check_command_run(ports: LandingPorts, top: Path, command: object, base: str) -> TextResult:
    """Run command, [land] check_command's argv with each "{base}" in it replaced by base and a leading ~ in each part
    expanded to this machine's home, in top, and return the finished process whatever its exit code. It is given no
    paths.

    Raises RuntimeError when command is not a non-empty list of str (nothing is run) or when the run
    cannot be started (OSError)."""
    if not (isinstance(command, list) and command and all(isinstance(part, str) for part in command)):
        raise RuntimeError("[land] check_command is not a non-empty list of strings")
    try:
        return ports.run_tool([ports.files.expanduser(part.replace("{base}", base)) for part in command], cwd=top)
    except OSError as e:
        raise RuntimeError(f"check_command did not finish: {e}") from e


def print_tool_findings(ports: LandingPorts, report: dict, rules: str) -> None:
    """Print each error finding as `<path>:<line> Reason: <rule> <what> (<kind>)` (`<path> Reason: ...` when its line
    is null), then each rule that covers nothing as `<rules> Reason: <rule> covers nothing (rule-file)`."""
    # The recorder has checked the report: findings is a list of objects, each error one with its fields, and
    # covers_nothing: absent or null lists no rule; otherwise a list of objects each with a str rule.
    for f in report["findings"]:
        if f.get("severity") == "error":
            where = f["path"] if f["line"] is None else f"{f['path']}:{f['line']}"
            ports.output(f"{where} Reason: {f['rule']} {f['what']} ({f['kind']})")
    for entry in report.get("covers_nothing") or []:
        ports.output(f"{rules} Reason: {entry['rule']} covers nothing (rule-file)")


def report_at_top(report: dict, stdout: str, rules: str) -> tuple[dict, str]:
    """(report, stdout) with each finding's "path" relative to the repository top, for rule file rules (a path
    relative to the top): cctao reads only the files under that file's folder and reports each path relative to it.

    When that folder is the top itself (rules has no folder, as tao.toml) or report's findings is not a list,
    report and stdout come back as given. Otherwise the folder is joined onto each finding's str path, and the report
    comes back with that path in each and stdout as that report's JSON. A finding that is not an object or has no str
    path is kept as it is: the recorder refuses one that is not an object, and one with no str path when its severity
    is error (it drops the others); covers_nothing names rules, not paths, and is kept."""
    folder = posixpath.dirname(rules)
    if not folder or not isinstance(report.get("findings"), list):
        return report, stdout
    at_top = {**report, "findings": [_at(f, folder) for f in report["findings"]]}
    return at_top, json.dumps(at_top)


def _at(finding: object, folder: str) -> object:
    """finding with folder joined onto its path when it is an object with a str path; else finding as it is."""
    if isinstance(finding, dict) and isinstance(finding.get("path"), str):
        return {**finding, "path": posixpath.join(folder, finding["path"])}
    return finding
