# cmd_alpha_install: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_alpha_install(team, args):
    """Install land-check and the clone on the validation tier.

    On a local tier install_land_check clones the repo when .git is missing and rewrites the clone's land-check; on a
    remote tier it rewrites ~/bin/land-check on the host. A running validation reads that script, so the install
    waits for its validate_lock."""
    a = alpha_cfg(team) or die("no [land.alphallm] host, path and suite in the manifest")
    with validate_lock(team):
        error = install_land_check(team, a)
    if error is not None:
        die(f"alpha-install failed: {error}")
    if a.get("local"):
        print(f"installed land-check in {a['path']}")
        return
    print(f"installed ~/bin/land-check on {a['host']}; clone {a['path']} ok")
