import json

from dan.hooks.agent_effort_guard.log_path import log_path


def append_row(ctx, row):
    try:
        path = log_path(ctx)
        ctx.ports.files.ensure_folder(path.parent)
        ctx.ports.files.append(path, json.dumps(row) + "\n")
    except OSError:
        pass
