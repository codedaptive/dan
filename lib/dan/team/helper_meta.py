"""helper_meta: a helper agent's meta file, read as a JSON object."""
import json


def helper_meta(files, folder, agent):
    """The helper's `agent-<id>.meta.json` object, or {} when it is missing or not a JSON object."""
    try:
        meta = json.loads(files.read_text(folder / f"agent-{agent}.meta.json"))
    except (OSError, ValueError):
        return {}
    return meta if isinstance(meta, dict) else {}
