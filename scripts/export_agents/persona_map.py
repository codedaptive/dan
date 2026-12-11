"""persona_map: persona word -> shipped name (or None), built from the catalog so no persona word is written in code."""
import csv
import re
import tomllib
from pathlib import Path

from export_agents.front_matter import front_matter
from export_agents.shipped_names import shipped_names

ALIASES = Path(__file__).with_name("persona_aliases.toml")


def persona_map(catalog: Path, mapping: dict) -> dict[str, str | None]:
    """Each role file's `persona` (lower case) maps to its role's shipped name; then each Claude-roster persona not yet
    mapped maps to its row's role's name; then persona_aliases.toml adds seat names for words the catalog holds only
    as role names. A word with two shipped names, or with no shipped role at all, maps to None (its sentence drops).
    "Coordinator-<zone>" is used as "Coordinator"."""
    names = {agent: re.sub(r"-<[^>]*>$", "", name) for agent, name in shipped_names(mapping).items()}
    catalog = Path(catalog)
    found: dict[str, set] = {}
    for path in sorted([*catalog.glob("roles/*.md"), *catalog.glob("products/codeteam/roles/*.md")]):
        persona = front_matter(path.read_text())[0].get("persona", "").lower()
        base = path.stem.removesuffix("-fixforward").removesuffix("-fold")
        if persona:
            found.setdefault(persona, set()).add(names.get(base))
    personas = _resolve(found)
    roster: dict[str, set] = {}
    with open(catalog / "rosters" / "claude.csv", newline="") as fh:
        for row in csv.DictReader(fh):
            persona = row["persona"].lower()
            if persona and persona not in personas:
                roster.setdefault(persona, set()).add(names.get(row["role"]))
    personas.update(_resolve(roster))
    seats = mapping["seats"]
    for word, seat in tomllib.loads(ALIASES.read_text()).items():
        if seat in seats:
            personas[word.lower()] = re.sub(r"-<[^>]*>$", "", seats[seat]["name"])
    return personas


def _resolve(found: dict[str, set]) -> dict[str, str | None]:
    """One shipped name -> that name; none, or two -> None. A role not shipped adds nothing beside a shipped one."""
    out = {}
    for word, candidates in found.items():
        shipped = candidates - {None}
        out[word] = next(iter(shipped)) if len(shipped) == 1 else None
    return out
