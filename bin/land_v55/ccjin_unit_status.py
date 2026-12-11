from __future__ import annotations

host: object


def ccjin_unit_status(team: Team, tree: str) -> dict[str, str]:
    """{check id: verdict} from `ccjin status --level unit --json` run in tree with the team's unit env (SPEC v5.5 §5
    step 2); {} when ccjin is not found, its answer cannot be read, or the answer lists a problem, which proves
    nothing."""
    ccjin = host.find_tool("ccjin")[0]
    if not ccjin:
        return {}
    try:
        answer = host.json.loads(host.subprocess.run([ccjin, "status", "--level", "unit", "--json"], cwd=tree,
                                                     env=host.team_env(team, "unit"), capture_output=True,
                                                     text=True).stdout)
    except (OSError, ValueError):
        return {}
    if not isinstance(answer, dict) or "error" in answer or answer.get("problems"):
        return {}
    return {check.get("id"): check.get("verdict") for check in answer.get("checks") or [] if isinstance(check, dict)}
