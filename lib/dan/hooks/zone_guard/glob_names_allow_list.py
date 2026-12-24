import fnmatch
import os

from dan.hooks.words.kernel_path import kernel_path


_GLOB = "*?["


def _parts(p):
    return [c for c in p.split(os.sep) if c]


def _first_glob(parts):
    return next((i for i, c in enumerate(parts) if any(g in c for g in _GLOB)), None)


def glob_names_allow_list(ctx, pattern, cwd):
    if ctx.TEAM_ROOT is None or (cwd is None and not os.path.isabs(ctx.expand(pattern))):
        return False
    parts = os.path.join(cwd or "", ctx.expand(pattern)).split(os.sep)
    k = _first_glob(parts)
    if k is None:
        return False
    suffix = [c for c in parts[k:] if c not in ("", ".")]
    if ".." in suffix:
        return True
    full = _parts(kernel_path(ctx.ports.files, os.sep.join(parts[:k]) or os.sep, cwd or "")) + suffix
    control = _parts(ctx.ports.files.realpath(ctx.TEAM_ROOT / "team" / "guard-allow.toml"))
    return len(full) <= len(control) and all(
        fnmatch.fnmatchcase(c.casefold(), p.casefold()) for c, p in zip(control, full)
    )
