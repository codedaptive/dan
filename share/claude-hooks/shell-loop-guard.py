#!/usr/bin/env python3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))), "lib"))
sys.dont_write_bytecode = True

if __name__ == "__main__":
    try:
        from dan.hooks.shell_loop_guard.main import decide
        out = decide(sys.stdin.read())
        if out:
            print(out)
    except Exception:
        pass
