"""The arguments of zone-tool commit-record: (commit, key or None)."""
from zone_tool.usage_error import usage_error


def commit_record_options(args: list[str]) -> tuple[str, str | None]:
    if len(args) not in (1, 3) or args[1:2] not in ([], ["--key"]) or args[0].startswith("-"):
        usage_error("usage: zone-tool commit-record <commit> [--key K]")
    return args[0], " ".join(args[2].split()) if len(args) == 3 else None
