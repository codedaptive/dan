"""keep_disk_writes: the fields another writer saved between a caller's load and its save."""
_MISSING = object()


def keep_disk_writes(st: dict, base: dict, disk: dict) -> None:
    """Copy into st each disk field another writer changed since base was loaded and st left as base had it.

    A field st changed keeps st's value; a field absent on disk is never deleted from st."""
    for key, saved in disk.items():
        rec = st.get(key, {})
        if not isinstance(saved, dict) or not isinstance(rec, dict):
            continue
        was = base.get(key) if isinstance(base.get(key), dict) else {}
        fields = {field: value for field, value in saved.items()
                  if was.get(field, _MISSING) != value and rec.get(field, _MISSING) == was.get(field, _MISSING)}
        if fields:
            st.setdefault(key, {}).update(fields)
