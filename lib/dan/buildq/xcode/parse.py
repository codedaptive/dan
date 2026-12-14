import re
import sys

from dan.buildq.xcode.constants import FALLBACK
from dan.buildq.xcode.say import say


def parse(args):
    filters, skips, traits, parallel = [], [], [], None
    build_only, asan = False, False
    i = 0
    while i < len(args):
        a = args[i]
        nxt = args[i + 1] if i + 1 < len(args) else None
        if a in ("--filter", "--skip", "--traits") and nxt is not None:
            {"--filter": filters, "--skip": skips, "--traits": traits}[a].append(nxt)
            i += 2
            continue
        m = re.fullmatch(r"--(filter|skip|traits)=(.*)", a)
        if m:
            {"filter": filters, "skip": skips, "traits": traits}[m.group(1)].append(m.group(2))
        elif a == "--build-only":       # make warm: compile the tests, run nothing
            build_only = True
        elif a == "--list":             # compile, then print every test identifier
            build_only = "list"
        elif a == "--sanitize=address":  # make test-asan
            asan = True
        elif a == "--no-parallel":
            parallel = "NO"
        elif a == "--parallel":
            parallel = "YES"
        else:
            say(f"no xcodebuild form for {a!r}")
            sys.exit(FALLBACK)
        i += 1
    extra = [t for spec in traits for t in spec.split(",") if t and t != "default"]
    return filters, skips, extra, parallel, build_only, asan
