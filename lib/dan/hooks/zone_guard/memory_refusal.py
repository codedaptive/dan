from collections.abc import Callable

from dan.hooks.zone_guard.memory_rule import memory_rule


def memory_refusal(
    found: tuple[str, str], path: str, how: str, seat: str, agent: str | None,
    check: Callable[..., str | None],
) -> str | None:
    kind, name = found
    source = "(herdr-core §10.8.3)"
    if kind == "ledger":
        return f"`{path}` is another team's ledger ({name}): no role reads or writes it {source}"
    if kind == "old-handoff":
        return (f"`{path}` is an old handoff file, and no seat of this team has `{name}` as its home, "
                f"so the zone guard refuses it {source}")
    if kind != "handoff":
        return f"`{path}` is memory of an unknown kind ({kind}) {source}"
    target = None if name == seat else name
    rule = memory_rule(check, "repo", "handoff", "read" if how == "read" else "read-write", target=target, agent=agent)
    if rule is None:
        return None
    if target is None:
        return f"`{path}` is this seat's handoff: {rule} {source}"
    return f"`{path}` is another seat's handoff ({target}): {rule} {source}"
