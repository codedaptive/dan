import json
from pathlib import Path

from dan.failures.integration import step_refused
from dan.failures.refusal_tool import refusal_tool
from dan.failures.tool_owner import tool_owner
from dan.integration.batch_step_zone import batch_step_zone


def _notices(team, land, refused: list[tuple[str, str]]) -> dict[str, list[str]]:
    notices: dict[str, list[str]] = {}
    for name, reason in refused:
        session = "creator"
        if "zit_skip" in reason:
            session = land.zone_session(team, batch_step_zone(team, land, name))
        detail = f"{name}: {reason}"
        if (tool := refusal_tool(reason)) != "ccdan":
            detail += f" (owner: {tool_owner(tool)})"
        notices.setdefault(session, []).append(detail)
    return notices


def _hold_entries(team, land, items: list[tuple[Path, dict]], refused: list[tuple[str, str]]) -> str:
    because = "tool fault: " + "; ".join(f"{name}: {reason}" for name, reason in refused)
    with land.Lock(team):
        for path, _ in items:
            if not land.files.exists(path):
                continue
            entry = json.loads(land.files.read_text(path))
            entry["hold"] = {"by": "queue-run", "at": land.now(), "because": because}
            land.files.write_text(path, json.dumps(entry, indent=1) + "\n")
    wos = [wo for _, entry in items for wo, _ in land.entry_members(entry)]
    team.log({"time": land.now(), "wos": wos, "result": "integration held", "reason": because})
    release = "\n".join(f"codeteam-land {team.manifest} land-hold {land.entry_members(entry)[0][0]} --release"
                        for _, entry in items)
    return f" Held: {', '.join(wos)}. After fixing the fault, release with:\n{release}"


def batch_held(team, land, items: list[tuple[Path, dict]], run: dict) -> None:
    refused = [(step["name"], step["refused"]) for step in run["results"] if step_refused(step["outcome"])]
    held = _hold_entries(team, land, items, refused) if items else ""
    for session, details in _notices(team, land, refused).items():
        team.notify(session, "NOTE", f"Batch {run['commit'][:10]}: nothing landed. "
                    f"tool fault: {'; '.join(details)}.{held}")
