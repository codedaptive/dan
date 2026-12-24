"""The context check as launched for this seat."""
import json
import shlex

from dan.paths.context_state import context_state_path
from dan.paths.env_name import env_name

_CTX_WINDOW = env_name("CODETEAM_CTX_WINDOW")
_SWT = env_name("CODETEAM_SWT")
_HOME = env_name("CODETEAM_HOME")
_MANIFEST = env_name("CODETEAM_MANIFEST")
_CONTEXT_VARS = ("CT_CTX_PREPARE", _CTX_WINDOW, _SWT, _HOME, _MANIFEST, "CODEX_HOME")


def launch_context(files, launch_script):
    """Read the hook's settings from the script that started this seat."""
    env = {}
    try:
        lines = files.read_text(launch_script).splitlines()
    except OSError:
        return env
    for line in lines:
        name, _, value = line.removeprefix("export ").partition("=")
        if line.startswith("export ") and name in _CONTEXT_VARS:
            try:
                words = shlex.split(value)
            except ValueError:
                continue
            env[name] = words[0] if words else ""
    return env


def prepare_point(ports, env) -> float:
    """The hook's threshold, falling back to the loop environment and then the hook defaults."""
    fraction = env.get("CT_CTX_PREPARE") or ports.context("CT_CTX_PREPARE") or 0.70
    window = env.get(_CTX_WINDOW) or ports.context(_CTX_WINDOW) or 200_000
    return float(fraction) * int(window)


def context_warning(files, env, key, sid):
    """Only this session's warning counts. The next assistant record can be below the threshold again."""
    if not sid or not (env.get(_SWT) or env.get(_HOME) and env.get(_MANIFEST)):
        return None
    path = context_state_path(env.get(_SWT), env.get(_HOME), env.get(_MANIFEST), key)
    try:
        record = json.loads(files.read_text(path))
    except (OSError, ValueError):
        return None
    if isinstance(record, dict) and record.get("session") == sid and isinstance(record.get("prompted"), (int, float)):
        return record
    return None
