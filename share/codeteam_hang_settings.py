"""settings: the hang window and CPU threshold from the environment, for codeteam_hang.settings."""

from __future__ import annotations

host: object  # a live view of share/codeteam_hang.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_hang's behalf


def settings(env: host.Mapping[str, str]) -> tuple[float, float]:
    values = []
    for name, default in ((host.WINDOW_ENV, 600.0), (host.CPU_ENV, 1.0)):
        try:
            value = float(env.get(name, default))
        except ValueError:
            value = default
        values.append(value if host.math.isfinite(value) and value > 0 else default)
    return values[0], values[1]
