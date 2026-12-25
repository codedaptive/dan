from dan.ports.landing import LandingPorts


def proof_folder_parent(ports: LandingPorts) -> str:
    return ports.environment().get("TMPDIR") or "/tmp"
