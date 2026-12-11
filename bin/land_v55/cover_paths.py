from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cover_paths(folder: Path, paths: list[str]) -> list[str]:
    """The covers, each once and in `<ccjin> checks --json` order (run in folder with the process environment), of
    every check whose covers hold one of paths (in_cover): the folders those checks hash, which a sparse folder must
    hold for their receipts to be read. A check with covers [] covers the whole repository, which a sparse folder
    cannot hold, so it adds nothing. [] when ccjin is not found, or when its answer cannot be read (one line on stderr
    says so)."""
    ccjin = host.find_tool("ccjin")[0]
    if not ccjin:
        return []
    checks = host.ccjin_answer(ccjin, ["checks", "--json"], folder, dict(host.os.environ))
    if checks is None:
        print(f"ccjin checks --json in {folder} could not be read: the check covers are unknown; no cover is added",
              file=host.sys.stderr)
        return []
    found = []
    for check in checks:
        covers = check.get("covers") or []
        if covers and host.in_cover(covers, paths):
            found = list(dict.fromkeys([*found, *covers]))
    return found
