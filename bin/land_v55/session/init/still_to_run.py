from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def still_to_run(t) -> list[str]:
    """The steps init cannot run yet, as the lines it prints after "still to run: " (new-team.md steps 10a and 11).
    A team with [land] enabled gets land's four seams in the order they run (ccwuji setup, install-hook,
    alpha-install, service install); every team gets the herdr plugin seam."""
    land = [host.seam_ccwuji_setup(t), host.seam_install_hook(t), host.seam_alpha_install(t),
            host.seam_service_install(t)] if (t.m.get("land") or {}).get("enabled") else []
    return [*land, host.seam_herdr_teams(t)]
