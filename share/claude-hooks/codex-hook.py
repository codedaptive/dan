#!/usr/bin/env python3
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

_GUARDED = "--guarded"


def _hook_path(name: str, guarded: bool) -> Path | None:
    hook = Path(__file__).absolute().parent / name
    if name and "/" not in name and (not guarded or hook.suffix == ".py") and hook.is_file():
        return hook
    try:
        from dan.hooks.zone_guard.log import log
        from dan.program.hooks import session
        log(session(), "error", f"codex-hook: no hook named {name!r}")
    except Exception:
        pass
    return None


def _dispatch() -> int:
    guarded = sys.argv[1:2] == [_GUARDED]
    if guarded:
        del sys.argv[1]
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        from dan.paths.env_name import env_name
    except ImportError:
        if os.environ.get("CODETEAM_SESSION") and _hook_path(name, guarded):
            raise
        return 0
    if not os.environ.get(env_name("CODETEAM_SESSION")):
        return 0
    hook = _hook_path(name, guarded)
    if hook is None:
        return 0
    if guarded:
        sys.argv = [str(hook), *sys.argv[2:]]
        runpy.run_path(str(hook), init_globals={"_codex_dispatch": True}, run_name="__main__")
        return 0

    from dan.hooks.codex_answer import codex_answer
    data = sys.stdin.buffer.read()
    command = [sys.executable, "-I", __file__, _GUARDED, hook.name] if hook.suffix == ".py" else [str(hook)]
    result = subprocess.run([*command, *sys.argv[2:]], input=data, stdout=subprocess.PIPE)
    sys.stdout.write(codex_answer(json.loads(data).get("hook_event_name", ""), result.stdout.decode()))
    return result.returncode


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
    try:
        sys.exit(_dispatch())
    except ImportError as error:
        print(f"codex-hook: refused, import failed: {type(error).__name__}: {error}", file=sys.stderr)
        sys.exit(2)
