from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cover_members(team: Team, folder: Path, rec: dict, checks: list[str | None]) -> list[str]:
    """The change IDs, in batch order (landing_members), of the landing's members that lie in the cover of at least
    one of checks (SPEC v5.5 §8 step 3, "On a team that tests through ccjin", rule 3): the set ccjin hashes for the
    check's receipts. A member's files are its own commit's diff, `git diff --name-only --no-renames <commit>^ <commit>`
    in team.repo, not the record's "changed" (which also lists CodeGraph dependents); without renames a file the
    member moves counts by its old path and its new one, so a move out of a covered folder is in cover by its old
    path. A check takes the member in when
    `<ccjin> status --level integration <its files that are files in folder> --json`, run in folder with the
    integration environment, lists the check (ccjin's own selection: covers, also, the run file, pin files), when
    `<ccjin> checks --json` gives the check covers [] (the whole repository), or when one of its files that is not a
    file in folder (deleted) is in the check's covers (in_cover).
    A member that cannot be ruled out is in cover: a check None, ccjin not found, an answer that does not start or
    is not a JSON object with a checks list or has an "error" key, a check the checks answer lacks, or a diff that
    cannot be read."""
    members = host.landing_members(rec)
    ccjin = host.find_tool("ccjin")[0]
    if None in checks or not ccjin:
        return [member["change_id"] for member in members]
    env = host.team_env(team, "integration")
    listed = _answer(ccjin, ["checks", "--json"], folder, env)
    known = None if listed is None else {check.get("id"): check for check in listed}
    return [member["change_id"] for member in members
            if _takes_in(team, folder, ccjin, env, known, checks, member["commit"])]


def _takes_in(team: Team, folder: Path, ccjin: str, env: dict, known: dict | None, checks: list[str],
              commit: str) -> bool:
    files = _files(team, commit)
    if files is None or known is None or any(check not in known for check in checks):
        return True
    deleted = [path for path in files if not (folder / path).is_file()]
    if any(host.in_cover(known[check].get("covers") or [], deleted) for check in checks):
        return True
    present = [path for path in files if path not in deleted]
    if not present:
        return False
    status = _answer(ccjin, ["status", "--level", "integration", *present, "--json"], folder, env)
    return status is None or any(check.get("id") in checks for check in status)


def _files(team: Team, commit: str) -> list[str] | None:
    """The files the commit's own diff touches, or None when the diff cannot be read."""
    try:
        diff = host.git(team.repo, "diff", "--name-only", "--no-renames", f"{commit}^", commit, check=False)
    except OSError:
        return None
    return [path for path in diff.stdout.splitlines() if path] if diff.returncode == 0 else None


def _answer(ccjin: str, words: list[str], folder: Path, env: dict) -> list[dict] | None:
    """The checks list of `<ccjin> <words>` run in folder, or None when it does not start or its answer is not a JSON
    object with a checks list, or has an "error" key. Its exit code is not read: ccjin_has_checks says why."""
    try:
        answer = host.json.loads(host.subprocess.run([ccjin, *words], cwd=folder, env=env, capture_output=True,
                                                     text=True).stdout)
    except (OSError, ValueError):
        return None
    if isinstance(answer, dict) and "error" not in answer and isinstance(answer.get("checks"), list):
        return answer["checks"]
    return None
