import tomllib
from pathlib import Path

from .config_path import config_path


EXAMPLE_CONFIG = '''# Teams the codeteam herdr plugin manages (codeteam v2).
# autostart: on server start, try codeteam2 up --resume --if-was-up for this team.
#
# [[team]]
# manifest = "~/devlop/team-codeteam-jj/design/codeteam-jj/teams/forge.toml"
# autostart = true
'''


def configured_teams():
    """[(manifest path, autostart)] from teams.toml; writes a commented example if there is none."""
    p = config_path()
    if not p.exists():
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(EXAMPLE_CONFIG)
        except OSError:
            pass
        return []
    data = tomllib.loads(p.read_text())
    return [(str(Path(t["manifest"]).expanduser().resolve()), bool(t.get("autostart", False)))
            for t in data.get("team", []) if t.get("manifest")]
