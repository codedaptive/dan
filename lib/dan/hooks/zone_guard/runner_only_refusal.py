from dan.hooks.words.config import TEST_ROUTE
from dan.model.errors import Denied

_REFUSED_TYPES = frozenset({"test-writer", "port-coder-1", "port-coder-2", "port-coder-3",
                            "mechanical-coder-1", "mechanical-coder-2", "mechanical-coder-3"})
_MAKE_TARGETS = frozenset({"zone-test-one", "zone-test", "zone-check", "test-one", "test-one-no-features",
                           "test-repeat"})


def _runner_only(cmd: str, args: list[str]) -> bool:
    if cmd in ("make", "gmake"):
        return not _MAKE_TARGETS.isdisjoint(a for a in args if not a.startswith("-") and "=" not in a)
    return cmd == "zone-tool" and (args[:1] in (["test-one"], ["test"], ["check"]) or args[:2] == ["job", "submit"])


def runner_only_refusal(ctx, cmd: str, args: list[str]) -> None:
    """Raise Denied when a coder or test-writer subagent starts a check that is the test-runner's."""
    if ctx.state.AGENT_TYPE in _REFUSED_TYPES and _runner_only(cmd, args):
        raise Denied(TEST_ROUTE + "`make zone-test-one`, `make zone-test`, `make zone-check`, `make test-one`, "
                     "`make test-one-no-features`, `make test-repeat` and `zone-tool test-one`, `test`, `check`, "
                     "`job submit` are the test-runner's: the request lead starts the test-runner, which runs make "
                     "and returns the receipts")
