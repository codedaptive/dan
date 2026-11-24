import json
import os
import sys
from pathlib import Path

from harness_guard.config import MANIFEST
from harness_guard.deny import deny
from harness_guard.harness_roots import harness_roots
from harness_guard.refusal import refusal


def main():
    if not MANIFEST or Path(MANIFEST).stem == "codeteam":
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    try:
        what = refusal(data.get("tool_name", ""), data.get("tool_input") or {}, data.get("cwd") or os.getcwd(),
                       harness_roots())
    except (ValueError, RecursionError) as e:   # uncaught, Python exits 1, which Claude Code treats as non-blocking
        what = (f"the harness guard cannot read the input ({type(e).__name__}: {e}), such as a path holding a "
                f"NUL byte or a command nested too deep to judge")
    if what:
        deny(what)
