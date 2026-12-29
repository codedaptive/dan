#!/usr/bin/env python3
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
    from dan.paths.env_name import env_name

    name = sys.argv[1] if len(sys.argv) > 1 else ""
    hook = Path(__file__).absolute().parent / name
    if not os.environ.get(env_name("CODETEAM_SESSION")):
        sys.exit(0)
    if not name or "/" in name or not hook.is_file():
        try:
            from dan.hooks.zone_guard.log import log
            from dan.program.hooks import session
            log(session(), "error", f"codex-hook: no hook named {name!r}")
        except Exception:
            pass
        sys.exit(0)
    from dan.hooks.codex_answer import codex_answer
    data = sys.stdin.buffer.read()
    command = [sys.executable, str(hook)] if hook.suffix == ".py" else [str(hook)]
    result = subprocess.run([*command, *sys.argv[2:]], input=data, stdout=subprocess.PIPE)
    sys.stdout.write(codex_answer(json.loads(data).get("hook_event_name", ""), result.stdout.decode()))
    sys.exit(result.returncode)
