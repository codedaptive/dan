"""report_at_top: a cctao report's finding paths made relative to the repository top, for the tool-check command."""
from __future__ import annotations

import posixpath

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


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
    return at_top, host.json.dumps(at_top)


def _at(finding: object, folder: str) -> object:
    """finding with folder joined onto its path when it is an object with a str path; else finding as it is."""
    if isinstance(finding, dict) and isinstance(finding.get("path"), str):
        return {**finding, "path": posixpath.join(folder, finding["path"])}
    return finding
