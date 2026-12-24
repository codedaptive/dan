"""codeteam-own starts /usr/bin/ssh as a separate responsible process (macOS).

Accepted forms are ssh or /usr/bin/ssh, alone or under /usr/bin/timeout <n>. Bare ssh is pinned to /usr/bin/ssh.
Bob's ruling Q-43 (b), S-50 limits this network-access wrapper to ssh, read (decision 312) as the program
/usr/bin/ssh. macOS judges local-network access by the responsible program, and children inherit their parent's
responsibility. In D305's launchd measurements, Homebrew Python's ssh got "No route to host", while ssh started
through this wrapper connected. Disclaiming responsibility lets macOS judge the spawned command rather than the runner.
stdin, stdout and stderr are the caller's. TERM, INT and HUP are passed to the spawned command; its exit status is
returned, or 128 plus the signal number if it is signalled. Without the macOS responsibility call, the validated
command runs directly."""
from pathlib import Path

from dan.program.session import runtime_ports
from dan.runtime.own import Own


_SSH = "/usr/bin/ssh"


class _Owner(Own):
    @property
    def SSH(self):
        return _SSH


def own(root: Path, argv: list[str]) -> int:
    return _Owner(runtime_ports()).main(argv)
