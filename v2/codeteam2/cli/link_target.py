import tomllib
from pathlib import Path

from .peers import peers
from .team_manifest import team_manifest


def link_target(team, name: str) -> tuple[Path, str] | None:
    """Where a `link:<name>` message goes: another team named `name` (its manifest, to its orchestrator `orc`), else
    a manifest beside the sender's or in the checkout's teams/ folder (in that order, the sender's own left out) whose
    `[[assistants]]` has a session `name`: the first whose entry links the sender's product, else the first found
    (that manifest as found, to the session's name as the manifest writes it). None when neither is found."""
    low = name.lower()
    if low != str(team.product).lower():
        m = team_manifest(team, name)
        if m:
            return m, "orc"
    found = [(p, s) for _, manifests in peers(team) for p in manifests for s in _assistants(p)
             if str(s.get("name", "")).lower() == low]
    # Assistant names repeat across teams (Kong, Backporter): the one linked to this team is the one meant.
    prod = str(team.product).lower()
    linked = [(p, s) for p, s in found if prod in (str(x).lower() for x in s.get("links", []))]
    match = (linked or found or [None])[0]
    return (match[0], str(match[1]["name"])) if match else None


def _assistants(path):
    """The manifest's `[[assistants]]` entries; none for a manifest that cannot be read, decoded or parsed."""
    try:
        return tomllib.loads(path.read_text()).get("assistants", [])
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return []
