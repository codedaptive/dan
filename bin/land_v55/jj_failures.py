from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def jj_failures(what: str) -> Iterator[None]:
    """A library refusal or a failed git or ccwuji call as `<what>: <error>` on stderr, exit 1; when the command exits
    non-zero, the error ends with its own stderr, which may run to several lines."""
    try:
        yield
    except (host.codeteam_jj.JjError, ValueError) as e:
        host.die(f"{what}: {e}", 1)
