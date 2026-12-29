#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True

if __name__ == "__main__":
    if not os.environ.get("CODETEAM_SESSION"):
        if sys.argv[1:2] == ["codex-thread.py"]:
            from missing_session import missing_session
            missing_session()
        sys.exit(0)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
    from dan.hooks.codex_answer import codex_answer
    from dan.program.hooks import session

    ctx = session()
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    hook = Path(__file__).absolute().parent / name
    if not name or "/" in name or not ctx.isfile(hook):
        from dan.hooks.zone_guard.log import log
        log(ctx, "error", f"codex-hook: no hook named {name!r}")
        sys.exit(0)
    data = sys.stdin.buffer.read()
    if sys.argv[2:] in (["stop"], ["subagent-stop"]):
        data = json.dumps({**json.loads(data), "harness": "codex"}).encode()
    result = ctx.ports.proc.run([ctx.python, str(hook), *sys.argv[2:]], capture="stdout", stdin=data)
    if result.stdout:
        sys.stdout.write(codex_answer(json.loads(data).get("hook_event_name", ""), result.stdout.decode()))
    sys.exit(result.returncode)
