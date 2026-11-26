from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def load_average(a: dict) -> float | None:
    """The one-minute load average of the machine tier a runs on, logged with each load failure (SPEC v5.5 Stage 7
    step 5, creator #7311): os.getloadavg on a local tier, /proc/loadavg on a wsl tier, sysctl vm.loadavg on a mac
    tier; None when it cannot be read."""
    if a.get("local"):
        try:
            return host.os.getloadavg()[0]
        except OSError:
            return None
    try:
        r = host.ssh(a, "cat /proc/loadavg" if host.tier_host(a) else "sysctl -n vm.loadavg", timeout=60)
    except (OSError, host.subprocess.SubprocessError):
        return None
    # sysctl prints "{ 1.23 1.10 1.00 }" and /proc/loadavg "0.52 0.58 0.59 1/389 12345": the first number is the
    # one-minute average in both.
    first = host.re.search(r"\d+(?:\.\d+)?", r.stdout) if r.returncode == 0 else None
    return float(first[0]) if first else None
