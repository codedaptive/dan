import os

from zone_guard import state
from zone_guard.config import TEST_ROUTE
from zone_guard.denied import Denied

# ---------------------------------------------------------------- one test route (Bob, 2026-11-01)
# Tests run once, through `make zone-test-one`, whose record answers a repeat until something the tests can touch
# changes. Every other way to run them (cargo test, swift test, xcodebuild test, make test-one, the runner's own
# scripts) has no record and no cache, and was how sessions re-ran passing tests "to be sure". The whole zone suite
# (`make zone-test`) is the coordinator's: a subagent (a lead, coder, writer, reviewer) never runs it.
_DIRECT_TEST_MAKE = {"test-one", "test-one-no-features", "test-repeat"}
_TEST_HELPERS = ("moot-test-xcode.py", "swift-test-xcode", "moot-test")


def check_test_route(words):
    cmd = os.path.basename(words[0])
    args = words[1:]
    sub = next((w for w in args if not w.startswith("-") and not w.startswith("+")), "")
    why = ""
    if cmd == "cargo" and sub in ("test", "nextest", "bench"):
        why = f"`cargo {sub}`"
    elif cmd == "swift" and sub == "test":
        why = "`swift test`"
    elif cmd == "xcodebuild" and any(a in ("test", "test-without-building") for a in args):
        why = "`xcodebuild test`"
    elif cmd in ("make", "gmake"):
        if any(a in ("-n", "--dry-run", "--just-print", "--recon", "-q", "--question") for a in args):
            return
        targets = [a for a in args if not a.startswith("-") and "=" not in a]
        direct = [t for t in targets if t in _DIRECT_TEST_MAKE]
        if direct:
            why = f"`make {direct[0]}`"
        elif "zone-test" in targets and state.AGENT_ID:
            raise Denied(TEST_ROUTE + "`make zone-test` (the whole zone suite) is the coordinator's; a subagent "
                         "runs only the tests its brief names, with `make zone-test-one`")
    elif cmd in _TEST_HELPERS or words[0].endswith("/moot-test") or (
            cmd.startswith("python") and any(os.path.basename(a) in _TEST_HELPERS for a in args)):
        why = f"`{next((os.path.basename(w) for w in words if os.path.basename(w) in _TEST_HELPERS), cmd)}`"
    if why:
        raise Denied(TEST_ROUTE + f"{why} runs tests with no record and no cache; run them with "
                     "`make zone-test-one DIR=<package> [SWIFT_TEST_ARGS=...|CARGO_TEST_ARGS=...]`, which answers "
                     "from the record when nothing the tests touch has changed")
