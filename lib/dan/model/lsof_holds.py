def lsof_holds(listing: str, inode: int) -> bool:
    return f"i{inode}" in listing.splitlines()
