"""helper_meta: a helper agent's meta file, read as a JSON object."""
import json


def helper_meta(folder, agent):
    """The helper's `agent-<id>.meta.json` object, or {} when it is missing or not a JSON object."""
    try:
        meta = json.loads((folder / f"agent-{agent}.meta.json").read_text())
    except (OSError, ValueError):
        return {}
    return meta if isinstance(meta, dict) else {}
