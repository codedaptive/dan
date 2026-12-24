from dan.ports.cli import CommandPorts


def memory_access_check(
    ports: CommandPorts, verb: str, kind: str, action: str, *, target: str | None = None, scope: str = "repo",
) -> None:
    if target is None:
        rule = ports.memory_check(scope, kind, action)
    else:
        rule = ports.memory_check(scope, kind, action, target=target)
    if rule is not None:
        raise SystemExit(f"codeteam2 {verb}: {rule}; nothing was read or written.")
