import os

from dan.hooks.words.config import TEST_ROUTE
from dan.model.errors import Denied
from dan.hooks.zone_guard.jin_team import jin_team, refuse_direct_run

_TEST_HELPERS = ("moot-test-xcode.py", "swift-test-xcode", "moot-test")


def check_test_route(ctx, words):
    cmd = os.path.basename(words[0])
    args = words[1:]
    sub = next((w for w in args if not w.startswith("-") and not w.startswith("+")), "")
    why = ""
    if cmd == "cargo" and sub == "bench":
        why = "cargo bench"
    elif cmd in ("make", "gmake"):
        if any(a in ("-n", "--dry-run", "--just-print", "--recon", "-q", "--question") for a in args):
            return
        targets = [a for a in args if not a.startswith("-") and "=" not in a]
        if "zone-test" in targets and ctx.state.AGENT_ID:
            refuse_direct_run(ctx)
            raise Denied(TEST_ROUTE + "`make zone-test` (the whole zone suite) is the coordinator's; a subagent "
                         "runs only the tests its brief names, with `make zone-test-one`")
    elif cmd in _TEST_HELPERS or words[0].endswith("/moot-test") or (
            cmd.startswith("python") and any(os.path.basename(a) in _TEST_HELPERS for a in args)):
        why = next((os.path.basename(w) for w in words if os.path.basename(w) in _TEST_HELPERS), cmd)
    if why:
        refuse_direct_run(ctx)
        raise Denied(TEST_ROUTE + f"`{why}` runs tests with no record and no cache; " + _advice(ctx, why))


def _advice(ctx, command: str) -> str:
    if not jin_team(ctx):
        return ("run them with `make zone-test-one DIR=<package> [SWIFT_TEST_ARGS=...|CARGO_TEST_ARGS=...]`, "
                "which answers from the record when nothing the tests touch has changed")
    match command:
        case "cargo bench":
            route = "ccjin run -- cargo test --manifest-path <package>/Cargo.toml"
        case "swift-test-xcode" | "moot-test-xcode.py":
            route = "ccjin run -- swift test --package-path <package>"
        case _:
            route = "make zone-test-one DIR=<package>"
    return f"run the package's tests through Jin, unfiltered: `{route}`"
