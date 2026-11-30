# cache_shell: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cache_shell(tree: Path) -> bool:
    """Whether tree is a real (non-symlink) directory whose every entry is generated (generated_cache); an empty
    directory is one."""
    if tree.is_symlink() or not tree.is_dir():
        return False
    return all(generated_cache(entry) for entry in tree.iterdir())
