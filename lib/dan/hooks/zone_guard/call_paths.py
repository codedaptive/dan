_PATH_KEYS = ("file_path", "path", "notebook_path", "projectPath")
_SHELL_PUNCTUATION = "'\"`;|&()<>"


def call_paths(d: dict) -> list[str]:
    found = [d.get("cwd")]
    tool_input = d.get("tool_input") or {}
    found += [tool_input.get(k) for k in _PATH_KEYS]
    command = tool_input.get("command")
    if isinstance(command, str):
        found += [w.strip(_SHELL_PUNCTUATION) for w in command.split()]
    return [p for p in found if isinstance(p, str) and p.startswith("/")]
