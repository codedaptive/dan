from dataclasses import dataclass
from pathlib import Path


@dataclass
class Session:
    key: str            # "orc", an assistant's name, or a lane's name
    display: str        # Orc-Smoke, Kong, Coord-alpha
    kind: str           # "staff" or "lane"
    agent: str          # herdr agent name, also the pane label
    cwd: Path
