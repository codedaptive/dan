from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_zit(team, a):
    """Run the zone's integration tests in its folder on the zone's newest commit, holding the zone's ZIT lock so no
    join moves the zone meanwhile (SPEC v5.5 §6, §5.4). The folder is first widened to the zone's paths, its deps' and
    root_files, so a folder made under an older manifest builds. On a pass remove the zone's joined request folders. Exit 0
    pass, 3 fail."""
    host.require_v55("zit", team)
    folder = host.existing_zone_folder(team, "zit", a.zone)
    cfg = host.jj_config(team)
    key = f"zone/{a.zone}"
    with host.jj_failures(f"zit {a.zone}"), host.codeteam_jj.zit_lock(team.repo, key):
        host.codeteam_jj.widen_folder(folder, host.zone_folder_paths(team, a.zone), config=cfg)
        host.codeteam_jj.put_folder_on(folder, key, config=cfg)
        if not host.zit_passes(team, folder, a.zone):
            print(f"zit {a.zone}: FAIL")
            host.sys.exit(host.GATE)
        host.remove_joined(team, a.zone, cfg)
    print(f"zit {a.zone}: PASS")
