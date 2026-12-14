"""Status line and one raw measurement per turn. Claude reports cumulative token counts."""
import json
import os
import time


def capture(stdin, files, clock, folder, default_cwd):
    try:
        event = json.load(stdin)
    except (ValueError, RecursionError):
        return ""
    model = (event.get("model") or {}).get("display_name", "?")
    window = event.get("context_window") or {}
    tin = window.get("total_input_tokens") or 0
    tout = window.get("total_output_tokens") or 0
    usd = (event.get("cost") or {}).get("total_cost_usd") or 0
    cwd = (event.get("workspace") or {}).get("current_dir") or event.get("cwd") or default_cwd
    seconds, micros = divmod(clock.now_ns() // 1000, 1_000_000)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds))
    if micros:
        stamp += f".{micros:06d}"
    record = {
        "ts": stamp + "+00:00",
        "session_id": event.get("session_id") or "unknown",
        "cwd": cwd, "model": model,
        "total_input_tokens": tin, "total_output_tokens": tout, "total_cost_usd": usd,
        "raw": event,
    }
    try:
        files.ensure_folder(folder)
        path = os.path.join(folder, os.path.basename(cwd) + ".jsonl")
        files.append(path, (json.dumps(record) + "\n").encode("ascii"), locked=True)
    except Exception:
        pass  # A full or unwritable log must never break the terminal status line.
    return f"[{model}] {(tin + tout)/1000:.0f}k tok  ${usd:.2f}"
