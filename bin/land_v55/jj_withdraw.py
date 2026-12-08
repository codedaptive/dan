"""jj_withdraw: the zone's withdraw step, taking its squash back out of review (settled S-25), through the shared
layer's withdraw, which bin/codeteam-land gives it as host.codeteam_jj."""

from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def jj_withdraw(repo, zone_folder, origin, zone, *, config, run=None, lock=None, keep=None) -> codeteam_jj.Squash:
    """Withdraw the zone's squash out through codeteam_jj.withdraw (jj, or ccwuji under history "ccwuji"), with its
    arguments unchanged: `keep` gets the squash's commit ID before any write; under jj, FoldersOpen and Divergent are
    raised before `keep`; the returned Squash's `conflicted` is whether the zone's work (`<origin>..<zone>`) is
    conflicted, never under ccwuji."""
    return host.codeteam_jj.withdraw(repo, zone_folder, origin, zone, config=config, run=run, lock=lock, keep=keep)
