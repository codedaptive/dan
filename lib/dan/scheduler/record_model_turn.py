"""Keep the latest completed turn per model across all loops on this machine."""
import json
from pathlib import Path


def record_model_turn(files, family, epoch, path):
    path = Path(path)
    files.ensure_folder(path.parent)
    token = files.lock(path.with_name(path.name + ".lock"), mode=0o666)
    try:
        try:
            turns = json.loads(files.read_text(path))
        except (OSError, ValueError):
            turns = {}
        if not isinstance(turns, dict):
            turns = {}
        old = turns.get(family)
        turns[family] = max(float(epoch), old) if isinstance(old, (int, float)) else float(epoch)
        files.write_atomic(path, json.dumps(turns), mode=0o600)
    finally:
        files.unlock(token)
