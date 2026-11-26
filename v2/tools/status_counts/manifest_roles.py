"""A team's Orc and Designer names from its manifest, and the logs their messages are written to."""
from pathlib import Path


def manifest_roles(config: dict, team_root: Path) -> tuple[set[str], set[str], list[Path]]:
    """(Orc names, Designer names, log paths). The Orc names are "orc", Orc-<Product> and the manifest's orc_name
    when it is set; the logs are team/general.log, then each designer's channel log in name order."""
    product = config["product"]
    designers = sorted((entry for entry in config.get("assistants", []) if entry.get("role") == "designer"),
                       key=lambda entry: entry["name"])
    return (
        {"orc", "Orc-" + product[:1].upper() + product[1:], *([config["orc_name"]] if "orc_name" in config else [])},
        {entry["name"] for entry in designers},
        [team_root / "team" / "general.log", *(_channel_log(team_root, entry) for entry in designers)],
    )


def _channel_log(team_root: Path, assistant: dict) -> Path:
    """The assistant's channel log as bin/codeteam's assistant_channel resolves it: a managed assistant with a
    tier keeps it in its ledger under that tier; an external one, or one with its own home, in team/<name>.log."""
    if assistant.get("external", False) or not assistant.get("tier"):
        return team_root / "team" / f"{assistant['name']}.log"
    return team_root / assistant["tier"] / assistant["name"] / "ledger" / "channel.log"
