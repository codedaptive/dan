from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def zone_check_covers(team: Team, zone: str, folder: Path, levels: list[str]) -> list[str]:
    """The covers, once each, of the checks the zone's ccjin runs at each of levels, chosen as ccjin_zit chooses them:
    a zone named by ids (own_checks_scope None) its jin_checks.<level> ids, or orc's orchestrator_jin_checks.<level>
    ids (ccjin_run_args), a folder zone the
    level's checks in the jin.toml files of its own folder in folder (own_check_ids); those ids asked as
    `ccjin status <id>... --json` in folder with the team's integration env, each answer check's "covers" list. A
    level with no id asks nothing. Best effort: ccjin not found (find_tool), a check file that cannot be read, or an
    answer that is not JSON, has an "error" or has no checks list, gives nothing for that level; the run that
    follows names the cause in its own could-not-start or refusal."""
    ccjin, _ = host.find_tool("ccjin")
    if ccjin is None:
        return []
    env = host.team_env(team, "integration")
    scope = host.own_checks_scope(team, zone)
    covers: list[str] = []
    for level in levels:
        try:
            ids = host.ccjin_run_args(team, zone, level)[1:] if scope is None else host.own_check_ids(folder, *scope,
                                                                                                      level)
        except ValueError:
            ids = []
        if ids:
            covers += _status_covers(ccjin, [*ids, "--json"], folder, env)
    return list(dict.fromkeys(covers))


def _status_covers(ccjin: str, words: list[str], folder: Path, env: dict) -> list[str]:
    status = host.subprocess.run([ccjin, "status", *words], cwd=folder, env=env, capture_output=True, text=True)
    try:
        answer = host.json.loads(status.stdout)
    except ValueError:
        return []
    if not isinstance(answer, dict) or "error" in answer or not isinstance(answer.get("checks"), list):
        return []
    return [cover for check in answer["checks"] for cover in check.get("covers") or []]
