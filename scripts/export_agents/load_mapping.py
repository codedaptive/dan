"""load_mapping: reads the bundle's hand-written mapping.toml, which the export keeps byte for byte."""
import tomllib
from pathlib import Path


def load_mapping(out: Path) -> tuple[str, dict]:
    """Returns (the file's text as written, its parsed tables) for <out>/mapping.toml."""
    text = (Path(out) / "mapping.toml").read_text()
    return text, tomllib.loads(text)
