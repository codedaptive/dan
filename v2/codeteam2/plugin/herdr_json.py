import json
import subprocess

from .herdr_bin import herdr_bin


def herdr_json(*args):
    r = subprocess.run([herdr_bin(), *args], capture_output=True, text=True, timeout=20)
    for line in reversed(r.stdout.strip().splitlines()):
        if line.startswith("{"):
            try:
                return json.loads(line).get("result", {})
            except ValueError:
                pass
    return {}
