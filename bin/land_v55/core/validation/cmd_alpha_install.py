# cmd_alpha_install: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_alpha_install(team, args):
    """Install land-check and the clone on the validation tier.

    On a local tier whose clone's land-check already matches this codeteam-land's, it only adds any manifest
    [root_links] entry still missing beside the clone and prints `alpha-install: already done`; otherwise install_land_check clones the repo when .git is missing and rewrites the
    clone's land-check. On a remote tier it always rewrites ~/bin/land-check on the host. A running validation reads
    that script, so the install waits for its validate_lock."""
    a = alpha_cfg(team) or die("no [land.alphallm] host, path and suite in the manifest")
    with validate_lock(team):
        try:
            current = a.get("local") and installed_land_check_digest(a) == land_check_digest()
        except (Exception, SystemExit):
            current = False                         # an unreadable installed copy needs reinstalling
        if current:
            try:
                root_links(team, a["path"])         # a [root_links] entry added since the first install still links
            except OSError as ex:
                die(f"alpha-install failed: {ex}")
            print("alpha-install: already done")
            return
        error = install_land_check(team, a)
    if error is not None:
        die(f"alpha-install failed: {error}")
    if a.get("local"):
        print(f"installed land-check in {a['path']}")
        return
    print(f"installed ~/bin/land-check on {a['host']}; clone {a['path']} ok")
