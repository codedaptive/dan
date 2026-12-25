from pathlib import Path


def team_refusal(caller: str | None, team: str, manifest_path: Path) -> str | None:
    if not caller:
        return f"CODETEAM_TEAM is unset or empty: {manifest_path} is team {team}"
    if caller != team:
        return f"CODETEAM_TEAM={caller} is not team {team} of {manifest_path}"
    return None
