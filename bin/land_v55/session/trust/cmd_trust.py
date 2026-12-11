from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_trust(t: Team, args):
    team = host.load_team(t)
    ok, tries = host.trust_folders(host.launch_dirs(t, team))
    print(f"{t.product}: {ok} launch folders trusted")
