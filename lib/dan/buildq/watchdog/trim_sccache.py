def trim_sccache(ports, cap, cache=None):
    """Removes sccache's files, oldest modification first, until its folder holds no more than cap bytes. Returns
    (files removed, bytes freed)."""
    files, total = [], 0
    for path in ports.files.walk_files(cache or (ports.home / "Library" / "Caches" / "Mozilla.sccache")):
        try:
            st = ports.files.info(path, follow=False)
        except OSError:
            continue
        files.append((st.mtime, st.size, path))
        total += st.size
    removed = freed = 0
    for _, size, path in sorted(files):
        if total - freed <= cap:
            break
        try:
            ports.files.remove(path)
        except OSError:
            continue
        removed += 1
        freed += size
    return removed, freed
