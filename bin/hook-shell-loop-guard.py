#!/usr/bin/env python3
import sys

sys.dont_write_bytecode = True

if __name__ == "__main__":
    try:
        from dan.hooks.shell_loop_guard.main import decide
        out = decide(sys.stdin.read())
        if out:
            print(out)
    except Exception:
        pass
