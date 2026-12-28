from pathlib import Path

from dan.hooks.zone_guard.could_name_config import could_name_config

_ENTRY_CAP = 10_000


def could_land_config(ctx, name: str, source: Path | None) -> bool:
    if could_name_config(ctx, name):
        return True
    pending = [source] if source is not None else []
    remaining = _ENTRY_CAP
    files = ctx.ports.files
    try:
        while pending:
            folder = pending.pop()
            names = files.list_folder(folder)
            remaining -= len(names)
            if remaining < 0:
                return True
            for child in names:
                if could_name_config(ctx, child):
                    return True
                path = folder / child
                if files.info(path).is_dir:
                    pending.append(path)
    except OSError:
        return True
    return False
