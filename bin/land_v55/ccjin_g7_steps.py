from __future__ import annotations

from fnmatch import fnmatchcase

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def ccjin_g7_steps(team: Team, folder: Path, zones: list[str],
                   paths: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """G7's integration test step on a ccjin team (SPEC-tatertot-stage5 §1 "Which integration checks run", §2 G7), in
    place of zone_steps: every integration check whose covers take in a file the batch changed, whatever form the
    reached zones' lanes take. With ccjin 0.4.0 or later the selectors are _selectors' paths and check ids; before
    0.4.0, or with no ccjin found, ["."], every root-declared integration check. With no selectors, or when
    ccjin_has_checks says no check matches them, nothing runs: a line is printed and every reached zone is returned
    as having no check. Otherwise one step, ("ccjin integration", with " (<zones>)" when zones is not empty;
    `<ccjin> run --level integration <selectors...>`, each word shell-quoted; "ccjin" when it is not found, so the
    step fails when run), and no zone is returned. A status answer that cannot be read prints one line and keeps the
    step, which then fails at G7 on its own."""
    ccjin = host.find_tool("ccjin")[0]
    env = host.team_env(team, "integration")
    selectors = (_selectors(ccjin, folder, env, paths)
                 if ccjin and _version(ccjin, folder, env) >= (0, 4, 0) else ["."])
    checks = bool(selectors) and (not ccjin or host.ccjin_has_checks(ccjin, "integration", selectors, folder, env))
    if checks is False:
        print("G7: no integration check covers this batch, nothing runs")
        return [], list(zones)
    if isinstance(checks, str):
        print(f"G7: {checks}; its ccjin step runs and fails on it")
    words = (ccjin or "ccjin", "run", "--level", "integration", *selectors)
    name = f"ccjin integration ({', '.join(zones)})" if zones else "ccjin integration"
    return [(name, " ".join(host.shlex.quote(word) for word in words))], []


def _selectors(ccjin: str, folder: Path, env: dict, paths: list[str]) -> list[str]:
    """The batch's paths that are files in folder, in paths order, then from `ccjin checks --json` the ids of the
    integration checks whose covers take in a path that is not a file in folder (the batch deleted it; ccjin selects
    only paths in the git index, and at G7 the deletion is committed, so it would select no check for it), and of
    those with covers [] (the whole repository, so every batch), in the answer's order, without duplicates.
    ["."] (every integration check: none can be ruled out) with one printed line when the checks answer is not
    JSON, has an "error" key or has no checks list."""
    answer = host.subprocess.run([ccjin, "checks", "--json"], cwd=folder, env=env, capture_output=True, text=True)
    try:
        listed = host.json.loads(answer.stdout)
    except ValueError:
        listed = None
    if not (isinstance(listed, dict) and "error" not in listed and isinstance(listed.get("checks"), list)):
        print(f"G7: ccjin checks --json answered (exit {answer.returncode}): "
              f"{(answer.stdout.strip() or answer.stderr.strip())[:300]}; every integration check runs")
        return ["."]
    deleted = [path for path in paths if not (folder / path).is_file()]
    ids = [check["id"] for check in listed["checks"] if check["level"] == "integration"
           and (not check["covers"] or any(_covers(cover, path) for cover in check["covers"] for path in deleted))]
    return list(dict.fromkeys([*(path for path in paths if (folder / path).is_file()), *ids]))


def _covers(cover: str, path: str) -> bool:
    """ccjin's covers rule: the cover's "/"-separated parts match the path's leading parts one by one, each with a
    case-sensitive fnmatch, and the cover has no more parts than the path (`src` covers src/deep/d.py, `*.py` covers
    top.py but not src/a.py). One trailing "/" is stripped."""
    parts, path_parts = cover.removesuffix("/").split("/"), path.split("/")
    return len(parts) <= len(path_parts) and all(map(fnmatchcase, path_parts, parts))


def _version(ccjin: str, folder: Path, env: dict) -> tuple[int, ...]:
    """ccjin's version from the first line of `ccjin --version` (`ccjin <semver> (build <id>)`); (0,) when the
    answer cannot be read, which G7 treats as before 0.4.0."""
    answer = host.subprocess.run([ccjin, "--version"], cwd=folder, env=env, capture_output=True, text=True)
    found = host.re.match(r"ccjin (\d+)\.(\d+)\.(\d+)", answer.stdout.partition("\n")[0])
    return tuple(int(part) for part in found.groups()) if found else (0,)
