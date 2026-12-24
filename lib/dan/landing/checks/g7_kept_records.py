from dan.landing.checks.g7_kept_logs import g7_kept_logs
from dan.landing.land_files import INTEGRATION_FOLDER
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def g7_kept_records(ports: LandingPorts, team: Team, position: str, results: list[dict]) -> list[dict]:
    folder = team.root / INTEGRATION_FOLDER
    steps = [dict(result) for result in results]
    rows = []
    for step in steps:
        row = {"step": step["name"]}
        for printed in step.pop("records", []):
            path = folder / printed
            if is_file(path, ports=ports):
                row.setdefault("records", []).append(str(path))
            else:
                step.setdefault("records_missing", []).append(printed)
        rows.append(row)

    kept = ports.keep_stage2_records(team.dir, f"g7-{position[:10]}", rows)
    for step, row, sent in zip(steps, kept, rows, strict=True):
        if "records_error" in row:
            step["records_error"] = row["records_error"]
        elif row.get("records"):
            g7_kept_logs(ports, sent["records"], row["records"])
        if row.get("records"):
            step["records"] = row["records"]
    return steps
