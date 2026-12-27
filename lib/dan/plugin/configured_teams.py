import tomllib

from .config_path import config_path

EXAMPLE_CONFIG = '''# Teams the codeteam herdr plugin manages (codeteam v2).
#
# [[team]]
# manifest = "~/devlop/team-codeteam-jj/design/codeteam-jj/teams/forge.toml"
'''


def configured_teams(ports):
    """[manifest path] from teams.toml; writes a commented example if there is none."""
    p = config_path(ports)
    if not ports.files.exists(p):
        try:
            ports.files.ensure_folder(p.parent)
            ports.files.write_text(p, EXAMPLE_CONFIG)
        except OSError:
            pass
        return []
    data = tomllib.loads(ports.files.read_text(p))
    return [str(ports.files.resolve(ports.expand(t["manifest"])))
            for t in data.get("team", []) if t.get("manifest")]
