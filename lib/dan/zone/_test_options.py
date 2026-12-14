"""The options of zone-tool test: (values, the test command after --, or None without one)."""
import sys


def _test_options(args):
    values = {"--cached": False, "--single": False, "--key": "", "--salt": "", "--scope": None}
    it = iter(args)
    for a in it:
        if a in ("--cached", "--single"):
            values[a] = True
        elif a == "--timeout":
            next(it)
        elif a.startswith("--timeout="):
            continue
        elif a in values:
            values[a] = next(it)
        elif a == "--":
            return values, list(it)
        else:
            sys.exit(f"zone-tool test: unknown option {a}")
    return values, None
