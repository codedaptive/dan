import os
from collections.abc import Mapping

from dan.hooks.words.cargo_subcommand import cargo_subcommand
from dan.hooks.words.config import PKG_ROUTE, TEST_ROUTE
from dan.hooks.zone_guard.cargo_alias import cargo_alias
from dan.hooks.zone_guard.jin_team import PROVE, jin_team, refuse_direct_run
from dan.hooks.zone_guard.runner_only_refusal import runner_only_refusal
from dan.model.errors import Denied

_TEST_HELPERS = ("moot-test-xcode.py", "swift-test-xcode", "moot-test")


def _make(ctx, cmd: str, args: list[str]) -> None:
    if any(a in ("-n", "--dry-run", "--just-print", "--recon", "-q", "--question") for a in args):
        return
    runner_only_refusal(ctx, cmd, args)
    targets = [a for a in args if not a.startswith("-") and "=" not in a]
    if "zone-test" not in targets or not ctx.state.AGENT_ID or ctx.state.AGENT_TYPE == "test-runner":
        return
    restriction = "`make zone-test` (the whole zone suite) is the coordinator's"
    if jin_team(ctx):
        raise Denied(f"{PKG_ROUTE}Run tests only through {PROVE}. {restriction}; "
                     "this restriction is never lifted for a subagent.")
    raise Denied(f"{TEST_ROUTE}{restriction}; a subagent runs only the tests its brief names, with `make zone-test-one`")


def check_test_route(ctx, words: list[str], cwd: str | None, envs: Mapping[str, str] | None = None) -> None:
    cmd = os.path.basename(words[0])
    if cmd == "cargo":
        words = cargo_alias(ctx, words, cwd, envs or {})
    args = words[1:]
    why = ""
    if cmd == "cargo" and cargo_subcommand(args) == "bench":
        why = "cargo bench"
    elif cmd in ("make", "gmake"):
        _make(ctx, cmd, args)
    elif cmd == "zone-tool":
        runner_only_refusal(ctx, cmd, args)
    elif cmd in _TEST_HELPERS or words[0].endswith("/moot-test") or (
            cmd.startswith("python") and any(os.path.basename(a) in _TEST_HELPERS for a in args)):
        why = next((os.path.basename(w) for w in words if os.path.basename(w) in _TEST_HELPERS), cmd)
    if why and not refuse_direct_run(ctx, cwd, words):
        raise Denied(TEST_ROUTE + f"`{why}` runs tests with no record and no cache; "
                     "run them with `make zone-test-one DIR=<package> [SWIFT_TEST_ARGS=...|CARGO_TEST_ARGS=...]`, "
                     "which answers from the record when nothing the tests touch has changed")
