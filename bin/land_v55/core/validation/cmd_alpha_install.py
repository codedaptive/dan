# cmd_alpha_install: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_alpha_install(team, args):
    a = alpha_cfg(team) or die("no [land.alphallm] host, path and suite in the manifest")
    error = install_land_check(team, a)
    if error is not None:
        die(f"alpha-install failed: {error}")
    if a.get("local"):
        print(f"installed land-check in {a['path']}")
        return
    print(f"installed ~/bin/land-check on {a['host']}; clone {a['path']} ok")
