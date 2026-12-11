# lock_inputs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def lock_inputs(name: str, text: str | None):
    """The parts of a manifest named `name` that its lock records (LOCK_INPUTS), to compare two versions: a
    description, say, is not one. None for no manifest; the whole text for a manifest with no list or one that does
    not parse."""
    if text is None:
        return None
    keys = LOCK_INPUTS.get(name)
    if keys is None:
        return text
    try:
        data = json.loads(text) if name.endswith(".json") else tomllib.loads(text)
    except ValueError:
        return text

    def at(path):
        node = data
        for part in path.split("."):
            node = node.get(part) if isinstance(node, dict) else None
        return node
    return {key: at(key) for key in keys}
