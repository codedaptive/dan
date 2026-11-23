_MISSING = object()


def keep_disk_writes(st: dict, base: dict, disk: dict) -> list[str]:
    """Copy into st each disk field another writer changed since base was loaded and st left as base had it;
    return the changed keys. Fields st changed keep st's value; fields absent on disk are never deleted."""
    kept = []
    for key, saved in disk.items():
        rec = st.get(key, {})
        if not isinstance(saved, dict) or not isinstance(rec, dict):
            continue
        was = base.get(key) if isinstance(base.get(key), dict) else {}
        fields = {field: value for field, value in saved.items()
                  if was.get(field, _MISSING) != value and rec.get(field, _MISSING) == was.get(field, _MISSING)}
        if fields:
            st.setdefault(key, {}).update(fields)
            kept.append(key)
    return kept
