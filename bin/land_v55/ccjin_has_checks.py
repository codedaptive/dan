from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_has_checks(ccjin: str, level: str, path: str | list[str] | None, folder: Path, env: dict) -> bool | str:
    """Whether a folder zone has a check at level, from `ccjin status --level <level> <path> --json` run in folder
    (SPEC-tatertot-stage5 §2 G7, G9), for G7 and G9; a list of paths (G7's selectors) passes each of them, and path
    None (G9's integration and validation levels, which name no path) asks `ccjin status --level <level> --json`.
    False only when the answer's checks list is empty and it lists no problem: no check at the level, and ccjin run
    is not called. True when it lists a check or a problem: a problem (a check file with an error) is not "no check", so the gate runs
    `ccjin run` as usual, which exits 2 on it and fails.
    A str, the could-not-start line naming the answer, when the answer is not JSON, has an "error" key or has no checks
    list. Its exit code is not read: it is 6 with checks found and 2 both for no match and for a usage error, so the
    JSON decides."""
    paths = [] if path is None else [path] if isinstance(path, str) else path
    words = ["status", "--level", level, *paths, "--json"]
    status = host.subprocess.run([ccjin, *words], cwd=folder, env=env, capture_output=True, text=True)
    try:
        answer = host.json.loads(status.stdout)
    except ValueError:
        answer = None
    if isinstance(answer, dict) and "error" not in answer and isinstance(answer.get("checks"), list):
        return bool(answer["checks"] or answer.get("problems"))
    return (f"ccjin {' '.join(words)} answered (exit {status.returncode}): "
            f"{(status.stdout.strip() or status.stderr.strip())[:300]}")
