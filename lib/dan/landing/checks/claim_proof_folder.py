import json
from pathlib import Path

from dan.ports.landing import LandingPorts

OWNER_FILE = "owner.json"


def claim_proof_folder(ports: LandingPorts, scratch: Path) -> None:
    pid = ports.pid
    ports.files.write_text(scratch / OWNER_FILE, json.dumps({"pid": pid, "birth": ports.proc.birth(pid)}))
