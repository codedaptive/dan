"""A team's Orc and Designer names from its manifest, and the logs their messages are written to."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "codeteam_seat_name", Path(__file__).resolve().parents[3] / "share" / "codeteam_seat_name.py"
)
_seat_names = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_seat_names)


def manifest_roles(config: dict, team_root: Path) -> tuple[set[str], set[str], list[Path]]:
    """(Orc names, Designer names, log paths). The Orc names are "orc" and the orchestrator seat name.
    The logs are team/general.log, then each designer's channel log in name order."""
    designers = sorted((entry for entry in config.get("assistants", []) if entry.get("role") == "designer"),
                       key=lambda entry: entry["name"])
    seats = {key: name for key, name in config.get("seats", {}).items() if name}
    return (
        {"orc", _seat_names.seat_name({**config, "seats": seats}, "orchestrator")},
        {entry["name"] for entry in designers},
        [team_root / "team" / "general.log", *(_channel_log(team_root, entry) for entry in designers)],
    )


def _channel_log(team_root: Path, assistant: dict) -> Path:
    """The assistant's channel log as bin/codeteam's assistant_channel resolves it: a managed assistant with a
    tier keeps it in its ledger under that tier; an external one, or one with its own home, in team/<name>.log."""
    if assistant.get("external", False) or not assistant.get("tier"):
        return team_root / "team" / f"{assistant['name']}.log"
    return team_root / assistant["tier"] / assistant["name"] / "ledger" / "channel.log"
