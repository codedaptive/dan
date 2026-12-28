import tomllib

from dan.paths.install_root import install_root

from .config_path import config_path

EXAMPLE_CONFIG = f'''# Teams the codeteam herdr plugin manages (codeteam v2).
# autostart: on server start, try codeteam2 up --resume --if-was-up for this team.
#
# [[team]]
# manifest = "{install_root({}, str)}/teams/forge.toml"
# autostart = true
'''


def configured_teams(ports):
    """[(manifest path, autostart)] from teams.toml; writes a commented example if there is none."""
    p = config_path(ports)
    if not ports.files.exists(p):
        try:
            ports.files.ensure_folder(p.parent)
            ports.files.write_text(p, EXAMPLE_CONFIG)
        except OSError:
            pass
        return []
    data = tomllib.loads(ports.files.read_text(p))
    return [(str(ports.files.resolve(ports.expand(t["manifest"]))), bool(t.get("autostart", False)))
            for t in data.get("team", []) if t.get("manifest")]
