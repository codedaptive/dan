"""Print a usage message to stderr and exit 2."""
import sys


def usage_error(msg):
    print(msg, file=sys.stderr)
    raise SystemExit(2)
