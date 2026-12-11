# installed_land_check_digest: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def installed_land_check_digest(a: dict) -> str:
    if a.get("local"):
        try:
            return hashlib.sha256(Path(a["path"], ".git", "land-check").read_bytes()).hexdigest()
        except FileNotFoundError:
            return ""
    return ssh(a, "shasum -a 256 ~/bin/land-check 2>/dev/null | cut -c1-64", timeout=60).stdout.strip()
