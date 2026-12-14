"""Identify requests to leave out when rebuilding a moved zone's squash."""

from collections import Counter

host: object


def _request_counts(repo, revisions, run):
    log = host._git(["log", "--format=%(trailers:key=Wuji-Request,valueonly)%x00", revisions], repo, run=run)
    return Counter(value.strip() or None for value in log.stdout.split("\0")[:-1])


def _held_back(repo, origin, key, squash, run, *, message) -> tuple[str, ...]:
    try:
        requests = message.strip().removeprefix(host._caller_text(message)).strip().partition("\n\n")[0]
        lines = [line for line in requests.splitlines() if line.strip()]
        if not lines or not all(line.startswith("- ") and ": " in line for line in lines):
            raise host.JjError(f"squash {squash} has no readable request lines")
        carried = {line[2:].partition(": ")[0] for line in lines}
        source = host._git(["log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly)", squash],
                           repo, run=run).stdout.strip()
        if not source:
            raise host.JjError(f"squash {squash} has no Wuji-Squash-Of for {', '.join(sorted(carried))}")
        original = _request_counts(repo, f"{squash}^1..{source}", run)
        zone = _request_counts(repo, f"{origin}..refs/heads/{key}", run)
    except (host.JjError, OSError, UnicodeError) as error:
        raise host.JjError(f"{key}: cannot identify requests: {' '.join(str(error).splitlines())}") from error
    if zone[None] > original[None]:
        raise host.JjError(f"{key}: {zone[None] - original[None]} zone commits since the squash have no Wuji-Request")
    for name in carried:
        if not original[name] or zone[name] != original[name]:
            raise host.JjError(f"{key}: request {name} has {original[name]} source commits and {zone[name]} zone commits")
    return tuple(sorted(zone.keys() - carried - {None}))
