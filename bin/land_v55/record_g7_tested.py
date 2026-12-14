from __future__ import annotations

host: object


def record_g7_tested(team: Team, rec: dict) -> None:
    rec["g7_tested"] = host.out(team.repo, "rev-parse", f"refs/heads/{team.integration}")
    host.save_record(team.dir / host.LANDING_FILE, rec)
