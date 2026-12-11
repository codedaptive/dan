"""build_rules: the shipped rules: global.md scrubbed, and the product.md and team-layout.md templates init fills in."""
from pathlib import Path

from export_agents.scrub_at import scrub_at

TEMPLATES = Path(__file__).with_name("templates")


def build_rules(catalog: Path, personas: dict[str, str | None]) -> tuple[dict, list[str]]:
    """Returns ({"rules/<file>": (text, catalog sources)}, drop notes). The templates are not from the catalog and
    list no source. crew.md is build_crew's."""
    text, notes = scrub_at((Path(catalog) / "rules" / "global.md").read_text(), personas, "rules/global.md", 1)
    files = {"rules/global.md": (text, ["rules/global.md"])}
    for name in ("product.md", "team-layout.md"):
        files[f"rules/{name}"] = ((TEMPLATES / name).read_text(), [])
    return files, notes
