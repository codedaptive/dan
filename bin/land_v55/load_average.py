from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def load_average(a: dict) -> float | None:
    """The one-minute load average of the machine tier a runs on, logged with each load failure (SPEC v5.5 Stage 7
    step 5, creator #7311); None when it cannot be read."""
    if a.get("local"):
        try:
            return host.os.getloadavg()[0]
        except OSError:
            return None
    try:
        r = host.ssh(a, "sysctl -n vm.loadavg", timeout=60)
    except (OSError, host.subprocess.SubprocessError):
        return None
    # sysctl prints "{ 1.23 1.10 1.00 }".
    first = host.re.search(r"\d+(?:\.\d+)?", r.stdout) if r.returncode == 0 else None
    return float(first[0]) if first else None
