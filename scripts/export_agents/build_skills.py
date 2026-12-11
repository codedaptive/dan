"""build_skills: the shipped skills, each scrubbed (body and front-matter description)."""
from pathlib import Path

from export_agents.export_failed import ExportFailed
from export_agents.scrub_doc import scrub_doc


def build_skills(catalog: Path, ship: list[str], personas: dict[str, str | None]) -> tuple[dict, list[str]]:
    """Returns ({"skills/<s>/SKILL.md": (text, [catalog source])}, drop notes) for each skill in mapping.toml
    [skills].ship, read from products/codeteam/skills/ first, then skills/. A shipped skill the catalog lacks fails
    the export."""
    files, notes = {}, []
    for skill in ship:
        source = next((p for p in (f"products/codeteam/skills/{skill}/SKILL.md", f"skills/{skill}/SKILL.md")
                       if (Path(catalog) / p).is_file()), None)
        if source is None:
            raise ExportFailed(f"skill {skill} is in mapping.toml [skills].ship but not in the catalog")
        text, found = scrub_doc((Path(catalog) / source).read_text(), personas, source)
        files[f"skills/{skill}/SKILL.md"] = (text, [source])
        notes += found
    return files, notes
