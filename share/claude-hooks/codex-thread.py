#!/usr/bin/env python3
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
    from dan.paths.env_name import env_name

    if os.environ.get(env_name("CODETEAM_SESSION")):
        try:
            from dan.hooks.codex_thread import codex_thread
            from dan.program.hooks import session
            codex_thread(session())
        except ImportError:
            if globals().get("_codex_dispatch"):
                raise
        except Exception:
            pass
