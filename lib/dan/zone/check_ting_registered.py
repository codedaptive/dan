"""Whether Ting lists a checkout as a project of its own."""
import json

from dan.model.errors import ProcessError


def check_ting_registered(root, ccting, ports) -> str | None:
    """Why the exact root is not known to be registered, or None when it is."""
    unknown = f"cannot tell whether {root} is registered with Ting"
    try:
        result = ports.proc.run([ccting, "project", "list", "--json"], env=ports.env)
    except ProcessError as error:
        return f"{unknown} ({error}); nothing removed"
    if result.returncode:
        return f"{unknown} (exit {result.returncode}: {result.error_text().strip()}); nothing removed"
    try:
        roots = [project["root"] for project in json.loads(result.stdout)["projects"]]
    except (ValueError, TypeError, KeyError) as error:
        return f"{unknown} (unreadable project list: {error!r}); nothing removed"
    here = ports.files.resolve(root)
    if not any(ports.files.resolve(listed) == here for listed in roots):
        return f"{root} is not registered with Ting (no project has exactly this root); nothing removed"
    return None
