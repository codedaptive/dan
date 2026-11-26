from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def codegraph_run(argv: list[str]) -> tuple[int, str, str]:
    """Run one of the lookup's commands (codegraph, its one git check, or the seed tool bin/codeteam-seed-index by
    absolute path); return (exit code, stdout, stderr). The lookup's pool calls it from up to 16 threads at once
    (preflight_lookup's _WORKERS); each call is its own process and shares no state.
    The 600 s timeout is there so a hung command cannot hang the lookup: codegraph's reads and the git check are far
    inside it, and the seed tool clones a sibling's index, which its own comment puts at about a second.
    A missing program answers 127: "<program> not found" when argv[0] is a path (it has a "/"), else
    "<program> not found on PATH". A program without execute permission answers 126, "<program> is not executable".
    Any other OSError from the run (a file with the exec bit and no shebang raises "Exec format error") answers 126,
    "<program> could not be run: <reason>", the reason being the error's strerror, else the error itself.
    A timeout answers 124, "<program> timed out after 600 s"."""
    try:
        done = host.subprocess.run(argv, capture_output=True, text=True, timeout=600)
    except FileNotFoundError:
        where = "" if "/" in argv[0] else " on PATH"
        return 127, "", f"{argv[0]} not found{where}"
    except PermissionError:
        return 126, "", f"{argv[0]} is not executable"
    except OSError as e:
        return 126, "", f"{argv[0]} could not be run: {e.strerror or e}"
    except host.subprocess.TimeoutExpired:
        return 124, "", f"{argv[0]} timed out after 600 s"
    return done.returncode, done.stdout, done.stderr
