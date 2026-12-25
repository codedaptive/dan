from pathlib import Path

from dan.model.team_name import team_name


def manifest_info(ports, manifest):
    m = ports.files.read_manifest(manifest)
    return team_name(m.get("product"), Path(manifest).stem), m.get("v2", {}).get("herdr_session", "codeteam")
