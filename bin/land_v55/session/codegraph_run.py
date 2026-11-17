from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def codegraph_run(argv: list[str]) -> tuple[int, str, str]:
    """Run one of the lookup's commands (codegraph, or its one git check); return (exit code, stdout, stderr).
    The 600 s timeout is there so a hung command cannot hang the lookup: it is far past any read the lookup makes.
    A missing program answers 127 ("<program> not found on PATH"), a timeout 124."""
    try:
        done = host.subprocess.run(argv, capture_output=True, text=True, timeout=600)
    except FileNotFoundError:
        return 127, "", f"{argv[0]} not found on PATH"
    except host.subprocess.TimeoutExpired:
        return 124, "", f"{argv[0]} timed out after 600 s"
    return done.returncode, done.stdout, done.stderr
