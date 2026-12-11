# save_record: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def save_record(path: Path, record: dict | list) -> None:
    """Write a JSON record whole (D440, D442): to a temporary file of this writer's own beside it (its process and
    thread in the name, so two writers never share one), flushed to disk, then moved into place, so a reader finds
    the old record or the new one. A write that fails removes its temporary file and raises."""
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(temporary, "w") as f:
            f.write(json.dumps(record, indent=1) + "\n")
            f.flush()
            os.fsync(f.fileno())
        temporary.replace(path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
