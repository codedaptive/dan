# land_check_digest: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# Its own file though only ensure_land_check uses it: two public functions sit between them in load order.
def land_check_digest() -> str:
    # Hash the script itself: a hand-bumped version can be forgotten when its argument contract changes.
    return hashlib.sha256(REMOTE_CHECK.encode()).hexdigest()
