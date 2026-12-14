import json
from pathlib import Path

from dan.hooks.zone_guard.inside_walls import inside_walls


def _declares_workspace(ctx, file):
    """A pnpm-workspace.yaml, or a package.json with a "workspaces" key; a package.json that cannot be read, is too
    deeply nested to parse, or is not a JSON object counts too (the safe side: the manager may still take it for a
    workspace root)."""
    if file.name == "pnpm-workspace.yaml":
        return True
    try:
        data = json.loads(ctx.ports.files.read_text(file))
    except (OSError, ValueError, RecursionError):
        return True
    return not isinstance(data, dict) or "workspaces" in data


def outside_workspace_file(ctx, root):
    """The first workspace file in a folder above the project root `root` that is outside the session's walls, else
    None. A manager that finds one may take `root` for one of that workspace's members and install in the file's
    folder."""
    for folder in Path(root).parents:
        for file in (folder / "pnpm-workspace.yaml", folder / "package.json"):
            if ctx.ports.files.exists(file) and _declares_workspace(ctx, file) and not inside_walls(ctx, str(file)):
                return str(file)
    return None
